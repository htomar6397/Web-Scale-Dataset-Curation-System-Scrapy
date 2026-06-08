import pandas as pd
from typing import Dict, Any, List
from wsdcs.config import Config
from wsdcs.storage.mongo_client import get_db

class GDPRCleanupJob:
    def __init__(self):
        self.db = get_db()

    def run_purge(self) -> Dict[str, Any]:
        """
        Scans all blacklisted URLs or hashes, removes them from Gold Parquet files,
        and marks database document status as 'erased'.
        """
        blacklist = self.db.get_erasure_blacklist()
        if not blacklist:
            print("[GDPR Cleanup] Blacklist is empty. No records to purge.")
            return {"removed_count": 0, "status": "no_actions_needed"}

        print(f"[GDPR Cleanup] Processing erasure for {len(blacklist)} blacklisted values...")
        blacklist_set = set(blacklist)
        blacklist_list = list(blacklist_set)

        # 1. Update Parquet Files in GOLD_DIR
        gold_files = list(Config.GOLD_DIR.glob("*.parquet"))
        removed_count = 0
        
        for f in gold_files:
            try:
                df = pd.read_parquet(f)
                initial_len = len(df)
                
                filtered_df = df[
                    (~df["url"].isin(blacklist_list)) & 
                    (~df["content_hash"].isin(blacklist_list))
                ]
                
                final_len = len(filtered_df)
                diff = initial_len - final_len
                
                if diff > 0:
                    # Overwrite file with purged data
                    filtered_df.to_parquet(f, index=False)
                    removed_count += diff
                    print(f"[GDPR Cleanup] Overwrote {f.name}: purged {diff} rows.")
            except Exception as e:
                print(f"[GDPR Cleanup] Error cleaning gold file {f.name}: {e}")

        # 2. Update Parquet Files in PUBLISH_DIR
        publish_files = list(Config.PUBLISH_DIR.glob("**/*.parquet"))
        for f in publish_files:
            try:
                df = pd.read_parquet(f)
                initial_len = len(df)
                filtered_df = df[
                    (~df["url"].isin(blacklist_list)) & 
                    (~df["content_hash"].isin(blacklist_list))
                ]
                diff = initial_len - len(filtered_df)
                if diff > 0:
                    filtered_df.to_parquet(f, index=False)
                    print(f"[GDPR Cleanup] Overwrote publish split {f.name}: purged {diff} rows.")
            except Exception as e:
                print(f"[GDPR Cleanup] Error cleaning publish split {f.name}: {e}")

        # 3. Update status in metadata database
        # For every value in blacklist, update any documents with matching url/hash to 'erased'
        db_updated = 0
        for val in blacklist_set:
            # Check if val is a hash or a url
            doc = self.db.find_document_by_hash(val) or self.db.find_document_by_url(val)
            if doc:
                self.db.update_document_status(
                    content_hash=doc["content_hash"],
                    status="erased"
                )
                db_updated += 1

        print(f"[GDPR Cleanup] Completed. Purged {removed_count} instances from files. Updated {db_updated} db documents.")
        return {
            "removed_count": removed_count,
            "db_documents_updated": db_updated,
            "status": "completed"
        }
