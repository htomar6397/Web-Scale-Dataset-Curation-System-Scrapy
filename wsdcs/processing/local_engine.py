import json
import pandas as pd
import duckdb
from typing import List, Dict, Any
from wsdcs.config import Config
from wsdcs.processing.base import ProcessingEngine
from wsdcs.processing.dedup import LSHDeduplicator
from wsdcs.processing.scoring import QualityScorer
from wsdcs.extraction.extractor import HTMLDocumentExtractor
from wsdcs.storage.mongo_client import get_db
from wsdcs.storage.models import DocumentMetadata

class LocalProcessingEngine(ProcessingEngine):
    def __init__(self, run_id: str):
        super().__init__(run_id)
        self.db = get_db()
        self.extractor = HTMLDocumentExtractor()
        self.deduplicator = LSHDeduplicator()
        self.scorer = QualityScorer()

    def load_extracted_documents(self) -> List[Dict[str, Any]]:
        """
        Reads raw HTML JSON logs from RAW_DIR, parses them using HTMLDocumentExtractor,
        inserts into MongoDB/SQLite, and returns list of documents.
        """
        raw_files = list(Config.RAW_DIR.glob("*.json"))
        docs = []

        for f in raw_files:
            try:
                with open(f, "r", encoding="utf-8") as file:
                    item = json.load(file)
                    
                url = item["url"]
                html = item["html"]
                crawl_ts = item["crawl_timestamp"]
                
                # Check if already processed in metadata DB
                existing = self.db.find_document_by_url(url)
                if existing:
                    docs.append(existing)
                    continue

                # Run BeautifulSoup content extractor & quality gates
                doc_meta, error = self.extractor.extract_and_validate(html, url, crawl_ts)
                
                if error:
                    # Document failed extraction quality gates (e.g. too short)
                    print(f"Skipping document {url} due to: {error}")
                    continue

                if doc_meta:
                    doc_meta.dataset_version = self.run_id
                    # Insert metadata record into DB
                    self.db.insert_document(doc_meta)
                    docs.append(doc_meta.to_dict())
            except Exception as e:
                print(f"Error reading/extracting raw file {f.name}: {e}")

        return docs

    def run_deduplication(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        # Fetch domain trust scores from DB
        domain_trust_scores = {}
        for d in docs:
            from urllib.parse import urlparse
            domain = urlparse(d["url"]).netloc
            if domain not in domain_trust_scores:
                domain_trust_scores[domain] = self.db.get_domain_policy(domain).trust_score

        # Execute exact & near-duplicate checks
        processed_docs = self.deduplicator.deduplicate_batch(docs, domain_trust_scores)
        
        # Save updated deduplication status to database
        for d in processed_docs:
            self.db.update_document_status(
                content_hash=d["content_hash"],
                status=d["dedupe_status"],
                duplicate_of=d.get("duplicate_of")
            )
            
        return processed_docs

    def run_scoring(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        scored_docs = []
        for d in docs:
            # Only score canonical documents to save compute
            if d.get("dedupe_status") == "canonical":
                from urllib.parse import urlparse
                domain = urlparse(d["url"]).netloc
                trust_score = self.db.get_domain_policy(domain).trust_score

                score, breakdown, is_pii_blocked = self.scorer.compute_composite_score(d, trust_score)
                d["quality_score"] = score
                d["scores_breakdown"] = breakdown
                d["is_pii_blocked"] = is_pii_blocked
                
                # Update document in metadata database
                doc_meta = DocumentMetadata.from_dict(d)
                self.db.insert_document(doc_meta)
            else:
                d["quality_score"] = 0.0
                d["is_pii_blocked"] = False

            scored_docs.append(d)
        return scored_docs

    def save_processed_results(self, docs: List[Dict[str, Any]]):
        """
        Saves canonical, non-PII blocked documents to a Parquet file in GOLD_DIR.
        Utilizes DuckDB/Pandas for local file output.
        """
        # Filter for output: canonical and not PII blocked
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
            print("No canonical documents to export.")
            return

        df = pd.DataFrame(export_docs)
        
        # Output directory path
        out_file = Config.GOLD_DIR / f"{self.run_id}_gold.parquet"
        
        # Write using DuckDB
        con = duckdb.connect()
        con.execute("CREATE TABLE gold_table AS SELECT * FROM df")
        con.execute(f"COPY gold_table TO '{str(out_file).replace('\\', '/')}' (FORMAT PARQUET)")
        con.close()
        
        print(f"Saved {len(df)} canonical items to {out_file}")
