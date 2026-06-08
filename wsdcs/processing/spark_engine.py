import os
from typing import List, Dict, Any
from wsdcs.config import Config
from wsdcs.processing.base import ProcessingEngine
from wsdcs.storage.mongo_client import get_db

class SparkProcessingEngine(ProcessingEngine):
    def __init__(self, run_id: str):
        super().__init__(run_id)
        self.db = get_db()
        self.spark = self._init_spark()

    def _init_spark(self):
        """Initializes a PySpark session configured with Delta Lake packages."""
        try:
            from typing import Any
            from pyspark.sql import SparkSession
            builder: Any = SparkSession.builder
            session = builder \
                .appName(f"WSDCS-Spark-Engine-{self.run_id}") \
                .master("local[*]") \
                .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension") \
                .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog") \
                .config("spark.sql.shuffle.partitions", "4") \
                .getOrCreate()
            return session
        except Exception as e:
            print(f"Spark initialization failed: {e}. PySpark may not be configured in the path.")
            return None

    def load_extracted_documents(self) -> List[Dict[str, Any]]:
        """
        Loads document logs into Spark, runs BeautifulSoup extraction using a Spark UDF,
        and returns the results as Python dictionaries.
        """
        if not self.spark:
            print("Spark engine not initialized. Cannot run Spark pipeline.")
            return []

        from pyspark.sql.functions import udf, col
        from pyspark.sql.types import StructType, StructField, StringType, DoubleType, BooleanType
        import json

        # Define extraction schema matching DocumentMetadata
        extraction_schema = StructType([
            StructField("url", StringType(), True),
            StructField("content_hash", StringType(), True),
            StructField("text", StringType(), True),
            StructField("title", StringType(), True),
            StructField("author", StringType(), True),
            StructField("publication_date", StringType(), True),
            StructField("language", StringType(), True),
            StructField("language_confidence", DoubleType(), True),
            StructField("error", StringType(), True)
        ])

        # PySpark UDF wrapping HTMLDocumentExtractor
        def extract_udf_wrapper(html: str, url: str, crawl_ts: float):
            from wsdcs.extraction.extractor import HTMLDocumentExtractor
            extractor = HTMLDocumentExtractor()
            try:
                meta, error = extractor.extract_and_validate(html, url, crawl_ts)
                if error or not meta:
                    return (url, "", "", "", "", "", "unknown", 0.0, error or "extraction_failed")
                return (
                    meta.url, meta.content_hash, meta.text, meta.title or "",
                    meta.author or "", meta.publication_date or "", meta.language,
                    meta.language_confidence, ""
                )
            except Exception as ex:
                return (url, "", "", "", "", "", "unknown", 0.0, str(ex))

        spark_extract_udf = udf(extract_udf_wrapper, extraction_schema)

        # Read JSON logs from raw directory
        raw_path = str(Config.RAW_DIR / "*.json").replace('\\', '/')
        
        try:
            raw_df = self.spark.read.json(raw_path)
        except Exception as e:
            print(f"No raw files found by Spark at {raw_path}: {e}")
            return []

        # Run extraction UDF
        extracted_df = raw_df.withColumn(
            "extracted", 
            spark_extract_udf(col("html"), col("url"), col("crawl_timestamp"))
        ).select("extracted.*", col("crawl_timestamp"))

        # Filter out extraction errors
        valid_df = extracted_df.filter(col("error") == "")
        
        # Collect as dict list to align with shared stages
        collected = [row.asDict() for row in valid_df.collect()]
        
        # Save validated document structures to metadata DB
        for doc in collected:
            from wsdcs.storage.models import DocumentMetadata
            # Remove spark error flag
            doc.pop("error", None)
            doc_meta = DocumentMetadata.from_dict(doc)
            self.db.insert_document(doc_meta)

        return collected

    def run_deduplication(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Runs MinHash LSH and exact de-duplication.
        For Spark, we can leverage the same LSHDeduplicator on collected data,
        or build native PySpark LSH. To maintain exact consistency, we run LSHDeduplicator.
        """
        # Fetch domain trust scores from DB
        domain_trust_scores = {}
        for d in docs:
            from urllib.parse import urlparse
            domain = urlparse(d["url"]).netloc
            if domain not in domain_trust_scores:
                domain_trust_scores[domain] = self.db.get_domain_policy(domain).trust_score

        from wsdcs.processing.dedup import LSHDeduplicator
        deduplicator = LSHDeduplicator()
        processed_docs = deduplicator.deduplicate_batch(docs, domain_trust_scores)
        
        # Update metadata DB
        for d in processed_docs:
            self.db.update_document_status(
                content_hash=d["content_hash"],
                status=d["dedupe_status"],
                duplicate_of=d.get("duplicate_of")
            )
            
        return processed_docs

    def run_scoring(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Runs QualityScorer on canonical documents and updates MongoDB/SQLite."""
        from wsdcs.processing.scoring import QualityScorer
        from wsdcs.storage.models import DocumentMetadata
        
        scorer = QualityScorer()
        scored_docs = []
        
        for d in docs:
            if d.get("dedupe_status") == "canonical":
                from urllib.parse import urlparse
                domain = urlparse(d["url"]).netloc
                trust_score = self.db.get_domain_policy(domain).trust_score

                score, breakdown, is_pii_blocked = scorer.compute_composite_score(d, trust_score)
                d["quality_score"] = score
                d["scores_breakdown"] = breakdown
                d["is_pii_blocked"] = is_pii_blocked
                
                # Update DB
                doc_meta = DocumentMetadata.from_dict(d)
                self.db.insert_document(doc_meta)
            else:
                d["quality_score"] = 0.0
                d["is_pii_blocked"] = False

            scored_docs.append(d)
            
        return scored_docs

    def save_processed_results(self, docs: List[Dict[str, Any]]):
        """Writes deduplicated, scored canonical outputs to Delta Lake table."""
        if not self.spark:
            return

        export_docs = [
            {
                "text": d["text"],
                "url": d["url"],
                "language": d["language"],
                "quality_score": d["quality_score"],
                "content_hash": d["content_hash"],
                "crawl_timestamp": d["crawl_timestamp"],
                "dataset_version": self.run_id
            }
            for d in docs if d.get("dedupe_status") == "canonical" and not d.get("is_pii_blocked", False)
        ]

        if not export_docs:
            print("No canonical documents to write to Delta Lake.")
            return

        # Create Spark DataFrame
        df = self.spark.createDataFrame(export_docs)
        
        # Delta table location
        delta_path = str(Config.GOLD_DIR / "delta_table").replace('\\', '/')
        
        # Write to Delta table
        try:
            df.write.format("delta").mode("append").save(delta_path)
            print(f"Saved {len(export_docs)} canonical items to Delta table at: {delta_path}")
        except Exception as e:
            print(f"Delta table write failed: {e}. Falling back to writing standard Parquet files.")
            parquet_path = str(Config.GOLD_DIR / f"{self.run_id}_spark.parquet").replace('\\', '/')
            df.write.parquet(parquet_path, mode="overwrite")
            print(f"Saved to standard Parquet at: {parquet_path}")
