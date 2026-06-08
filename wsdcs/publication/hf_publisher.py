import os
import time
import pandas as pd
from pathlib import Path
from typing import Dict, Any, Tuple
from wsdcs.config import Config

class DatasetPublisher:
    def __init__(self, version: str):
        self.version = version
        self.publish_dir = Config.PUBLISH_DIR / version
        self.publish_dir.mkdir(parents=True, exist_ok=True)

    def load_gold_data(self) -> pd.DataFrame:
        """Loads all gold Parquet files for the current version."""
        gold_files = list(Config.GOLD_DIR.glob(f"{self.version}_*.parquet"))
        if not gold_files:
            # Check for spark delta tables or standard directories
            delta_path = Config.GOLD_DIR / "delta_table"
            if delta_path.exists():
                try:
                    import pyarrow.parquet as pq
                    return pq.read_table(str(delta_path)).to_pandas()
                except Exception as e:
                    print(f"Could not read delta table directly: {e}")
            
            # Look for any parquet files
            gold_files = list(Config.GOLD_DIR.glob("*.parquet"))
            
        if not gold_files:
            raise FileNotFoundError(f"No gold dataset files found in {Config.GOLD_DIR}")

        dfs = [pd.read_parquet(f) for f in gold_files]
        return pd.concat(dfs, ignore_index=True)

    def compile_splits(self, df: pd.DataFrame, train_ratio: float = 0.8, val_ratio: float = 0.1) -> Dict[str, pd.DataFrame]:
        """Divides the corpus into train, validation, and test splits."""
        # Shuffle dataset
        df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
        
        n = len(df)
        train_end = int(n * train_ratio)
        val_end = train_end + int(n * val_ratio)
        
        splits = {
            "train": df.iloc[:train_end],
            "validation": df.iloc[train_end:val_end],
            "test": df.iloc[val_end:]
        }
        return splits

    def generate_dataset_card(self, df: pd.DataFrame, splits: Dict[str, pd.DataFrame]) -> str:
        """Generates a markdown dataset card README.md with full statistics."""
        total_docs = len(df)
        
        # Calculate stats
        lang_dist = df["language"].value_counts().to_dict()
        
        # Estimate domain distribution
        def get_domain(url):
            from urllib.parse import urlparse
            return urlparse(url).netloc
        
        domains = df["url"].apply(get_domain)
        domain_dist = domains.value_counts().head(10).to_dict()

        # Format details
        lang_sec = "\n".join([f"*   **{lang}**: {count} ({count/total_docs*100:.1f}%)" for lang, count in lang_dist.items()])
        domain_sec = "\n".join([f"*   **{dom}**: {count}" for dom, count in domain_dist.items()])
        
        splits_sec = "\n".join([f"*   **{name}**: {len(split)} rows" for name, split in splits.items()])

        card = f"""---
pretty_name: Web-Scale Dataset Curation (WSDCS) Corpus
language:
- {', '.join(lang_dist.keys())}
tags:
- web-scraping
- text-curation
- ml-training
---

# Web-Scale Dataset Curation (WSDCS) Corpus - Version {self.version}

This dataset is published automatically by the Web-Scale Dataset Curation System (WSDCS) pipeline. It represents a fully deduplicated, quality-filtered, and compliance-audited web corpus.

## Dataset Summary

*   **Total Document Count**: {total_docs}
*   **Release Version**: {self.version}
*   **Published Timestamp**: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}

## Splits Information

{splits_sec}

## Corpus Statistics

### Language Distribution

{lang_sec}

### Top Domains Represented

{domain_sec}

## Curation Methodology

1.  **Distributed Ingestion**: Web data collected recursively using Scrapy with robots.txt enforcement.
2.  **Boilerplate Extraction**: BeautifulSoup removal of layout containers (`nav`, `header`, `footer`, `ads`).
3.  **Language Filtering**: FastText / LangDetect threshold gating (Confidence $\\ge$ 0.85).
4.  **Deduplication**:
    *   Exact SHA-256 content hashes dropped.
    *   Near-duplicate checks using 128-hash MinHash LSH (Jaccard similarity threshold = 0.80).
5.  **Quality Scoring**: Weighted Q-score including unigram perplexity (fluency), Sliding-window TTR (diversity), paragraph boundary punctuation (structure), and domain trust.
6.  **PII Scrubbing**: Regex filters checking for credit cards, SSNs, emails, and phone numbers. Documents exceeding 2% token density are purged.
"""
        return card

    def publish(self, train_ratio: float = 0.8, val_ratio: float = 0.1) -> Tuple[str, Dict[str, int]]:
        df = self.load_gold_data()
        splits = self.compile_splits(df, train_ratio, val_ratio)
        
        # Save Parquet shards for each split
        split_sizes = {}
        for name, split_df in splits.items():
            if len(split_df) > 0:
                split_file = self.publish_dir / f"{name}.parquet"
                split_df.to_parquet(split_file, index=False)
                split_sizes[name] = len(split_df)
                print(f"Saved dataset split: {name} ({len(split_df)} rows) -> {split_file}")
            else:
                split_sizes[name] = 0

        # Generate README.md dataset card
        readme_content = self.generate_dataset_card(df, splits)
        readme_file = self.publish_dir / "README.md"
        with open(readme_file, "w", encoding="utf-8") as f:
            f.write(readme_content)
        print(f"Generated Dataset Card -> {readme_file}")

        # Push to HF Hub if token configured
        if Config.HF_TOKEN and Config.HF_ORG_OR_USER:
            repo_id = f"{Config.HF_ORG_OR_USER}/wsdcs-corpus-{self.version}"
            print(f"Pushing dataset to Hugging Face Hub: {repo_id}...")
            try:
                from huggingface_hub import HfApi
                api = HfApi(token=Config.HF_TOKEN)
                api.create_repo(repo_id=repo_id, repo_type="dataset", exist_ok=True)
                api.upload_folder(
                    folder_path=str(self.publish_dir),
                    repo_id=repo_id,
                    repo_type="dataset"
                )
                print("Successfully pushed to Hugging Face Hub!")
                return repo_id, split_sizes
            except Exception as e:
                print(f"Failed to push to Hugging Face Hub: {e}")
                print("Dataset splits remain saved locally in publish directory.")
        else:
            print("HF_TOKEN or HF_ORG_OR_USER environment variables missing. Skipping Hugging Face upload.")
            
        return str(self.publish_dir), split_sizes
