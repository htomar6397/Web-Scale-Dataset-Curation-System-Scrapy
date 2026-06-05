import sqlite3
import json
import time
from typing import Dict, Any, List, Optional
from wsdcs.config import Config
from wsdcs.storage.models import DocumentMetadata, PipelineRun, DomainPolicy

class DatabaseAdapter:
    def insert_document(self, doc: DocumentMetadata) -> bool: raise NotImplementedError
    def find_document_by_url(self, url: str) -> Optional[Dict[str, Any]]: raise NotImplementedError
    def find_document_by_hash(self, content_hash: str) -> Optional[Dict[str, Any]]: raise NotImplementedError
    def update_document_status(self, content_hash: str, status: str, duplicate_of: Optional[str] = None, is_pii_blocked: bool = False) -> bool: raise NotImplementedError
    def get_erasure_blacklist(self) -> List[str]: raise NotImplementedError
    def add_to_erasure_blacklist(self, val: str) -> bool: raise NotImplementedError
    def register_pipeline_run(self, run: PipelineRun) -> bool: raise NotImplementedError
    def update_pipeline_run(self, run_id: str, status: str, output_count: int, error_message: Optional[str] = None) -> bool: raise NotImplementedError
    def get_domain_policy(self, domain: str) -> DomainPolicy: raise NotImplementedError
    def update_domain_policy(self, policy: DomainPolicy) -> bool: raise NotImplementedError
    def update_domain_last_crawled(self, domain: str, last_crawled: float) -> bool: raise NotImplementedError
    def list_documents(self, limit: int = 100) -> List[Dict[str, Any]]: raise NotImplementedError

# Real MongoDB Client Adapter
class MongoAdapter(DatabaseAdapter):
    def __init__(self, uri: str, db_name: str):
        from pymongo import MongoClient
        self.client = MongoClient(uri)
        self.db = self.client[db_name]
        self.documents = self.db["documents"]
        self.pipeline_runs = self.db["pipeline_runs"]
        self.domain_registry = self.db["domain_registry"]
        self.erasure_blacklist = self.db["erasure_blacklist"]
        
        # Ensure indexes
        self.documents.create_index("url", unique=True)
        self.documents.create_index("content_hash", unique=True)
        self.domain_registry.create_index("domain", unique=True)
        self.erasure_blacklist.create_index("value", unique=True)

    def insert_document(self, doc: DocumentMetadata) -> bool:
        try:
            self.documents.update_one(
                {"url": doc.url},
                {"$set": doc.to_dict()},
                upsert=True
            )
            return True
        except Exception as e:
            print(f"Mongo insert_document error: {e}")
            return False

    def find_document_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        return self.documents.find_one({"url": url})

    def find_document_by_hash(self, content_hash: str) -> Optional[Dict[str, Any]]:
        return self.documents.find_one({"content_hash": content_hash})

    def update_document_status(self, content_hash: str, status: str, duplicate_of: Optional[str] = None, is_pii_blocked: bool = False) -> bool:
        update_fields = {"dedupe_status": status, "is_pii_blocked": is_pii_blocked}
        if duplicate_of:
            update_fields["duplicate_of"] = duplicate_of
        res = self.documents.update_many(
            {"content_hash": content_hash},
            {"$set": update_fields}
        )
        return res.modified_count > 0

    def get_erasure_blacklist(self) -> List[str]:
        return [doc["value"] for doc in self.erasure_blacklist.find()]

    def add_to_erasure_blacklist(self, val: str) -> bool:
        try:
            self.erasure_blacklist.update_one(
                {"value": val},
                {"$set": {"value": val, "timestamp": time.time()}},
                upsert=True
            )
            # Mark matching existing documents as pending erasure
            self.documents.update_many(
                {"$or": [{"url": val}, {"content_hash": val}]},
                {"$set": {"dedupe_status": "pending_erasure"}}
            )
            return True
        except Exception as e:
            print(f"Mongo blacklist error: {e}")
            return False

    def register_pipeline_run(self, run: PipelineRun) -> bool:
        self.pipeline_runs.insert_one(run.to_dict())
        return True

    def update_pipeline_run(self, run_id: str, status: str, output_count: int, error_message: Optional[str] = None) -> bool:
        update_fields = {"status": status, "end_time": time.time(), "output_count": output_count}
        if error_message:
            update_fields["error_message"] = error_message
        self.pipeline_runs.update_one({"run_id": run_id}, {"$set": update_fields})
        return True

    def get_domain_policy(self, domain: str) -> DomainPolicy:
        doc = self.domain_registry.find_one({"domain": domain})
        if doc:
            return DomainPolicy(
                domain=doc["domain"],
                trust_score=doc.get("trust_score", 0.5),
                crawl_delay=doc.get("crawl_delay", 1.0),
                last_crawled=doc.get("last_crawled", 0.0),
                robots_txt_rules=doc.get("robots_txt_rules", {})
            )
        return DomainPolicy(domain=domain)

    def update_domain_policy(self, policy: DomainPolicy) -> bool:
        self.domain_registry.update_one(
            {"domain": policy.domain},
            {"$set": policy.to_dict()},
            upsert=True
        )
        return True

    def update_domain_last_crawled(self, domain: str, last_crawled: float) -> bool:
        self.domain_registry.update_one(
            {"domain": domain},
            {"$set": {"last_crawled": last_crawled}},
            upsert=True
        )
        return True

    def list_documents(self, limit: int = 100) -> List[Dict[str, Any]]:
        return list(self.documents.find().limit(limit))


# SQLite Fallback Client Adapter (For local run without MongoDB Atlas)
class SQLiteAdapter(DatabaseAdapter):
    def __init__(self, db_path: str = ":memory:"):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                url TEXT PRIMARY KEY,
                content_hash TEXT,
                language TEXT,
                language_confidence REAL,
                quality_score REAL,
                dedupe_status TEXT,
                duplicate_of TEXT,
                dataset_version TEXT,
                is_pii_blocked INTEGER,
                crawl_timestamp REAL,
                payload TEXT
            )
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_doc_hash ON documents(content_hash)")
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_runs (
                run_id TEXT PRIMARY KEY,
                stage TEXT,
                status TEXT,
                start_time REAL,
                end_time REAL,
                input_count INTEGER,
                output_count INTEGER,
                payload TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS domain_registry (
                domain TEXT PRIMARY KEY,
                trust_score REAL,
                crawl_delay REAL,
                last_crawled REAL,
                payload TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS erasure_blacklist (
                value TEXT PRIMARY KEY,
                timestamp REAL
            )
        """)
        self.conn.commit()

    def insert_document(self, doc: DocumentMetadata) -> bool:
        try:
            cursor = self.conn.cursor()
            data = doc.to_dict()
            payload = json.dumps(data)
            cursor.execute("""
                INSERT INTO documents (url, content_hash, language, language_confidence, quality_score, dedupe_status, duplicate_of, dataset_version, is_pii_blocked, crawl_timestamp, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(url) DO UPDATE SET
                    content_hash=excluded.content_hash,
                    language=excluded.language,
                    language_confidence=excluded.language_confidence,
                    quality_score=excluded.quality_score,
                    dedupe_status=excluded.dedupe_status,
                    duplicate_of=excluded.duplicate_of,
                    dataset_version=excluded.dataset_version,
                    is_pii_blocked=excluded.is_pii_blocked,
                    payload=excluded.payload
            """, (doc.url, doc.content_hash, doc.language, doc.language_confidence, doc.quality_score, doc.dedupe_status, doc.duplicate_of, doc.dataset_version, 1 if doc.is_pii_blocked else 0, doc.crawl_timestamp, payload))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite insert_document error: {e}")
            return False

    def find_document_by_url(self, url: str) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT payload FROM documents WHERE url = ?", (url,))
        row = cursor.fetchone()
        return json.loads(row["payload"]) if row else None

    def find_document_by_hash(self, content_hash: str) -> Optional[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT payload FROM documents WHERE content_hash = ? LIMIT 1", (content_hash,))
        row = cursor.fetchone()
        return json.loads(row["payload"]) if row else None

    def update_document_status(self, content_hash: str, status: str, duplicate_of: Optional[str] = None, is_pii_blocked: bool = False) -> bool:
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT url, payload FROM documents WHERE content_hash = ?", (content_hash,))
            rows = cursor.fetchall()
            if not rows:
                return False
            for row in rows:
                doc_dict = json.loads(row["payload"])
                doc_dict["dedupe_status"] = status
                doc_dict["is_pii_blocked"] = is_pii_blocked
                if duplicate_of:
                    doc_dict["duplicate_of"] = duplicate_of
                cursor.execute("""
                    UPDATE documents SET 
                        dedupe_status = ?, 
                        duplicate_of = ?, 
                        is_pii_blocked = ?, 
                        payload = ? 
                    WHERE url = ?
                """, (status, duplicate_of, 1 if is_pii_blocked else 0, json.dumps(doc_dict), row["url"]))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite update_document_status error: {e}")
            return False

    def get_erasure_blacklist(self) -> List[str]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT value FROM erasure_blacklist")
        return [row["value"] for row in cursor.fetchall()]

    def add_to_erasure_blacklist(self, val: str) -> bool:
        try:
            cursor = self.conn.cursor()
            cursor.execute("INSERT OR IGNORE INTO erasure_blacklist (value, timestamp) VALUES (?, ?)", (val, time.time()))
            
            # Update all documents in the DB matching the blacklist value
            cursor.execute("SELECT url, payload FROM documents WHERE url = ? OR content_hash = ?", (val, val))
            rows = cursor.fetchall()
            for row in rows:
                doc_dict = json.loads(row["payload"])
                doc_dict["dedupe_status"] = "pending_erasure"
                cursor.execute("UPDATE documents SET dedupe_status = ?, payload = ? WHERE url = ?", ("pending_erasure", json.dumps(doc_dict), row["url"]))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite blacklist error: {e}")
            return False

    def register_pipeline_run(self, run: PipelineRun) -> bool:
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO pipeline_runs (run_id, stage, status, start_time, end_time, input_count, output_count, payload)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (run.run_id, run.stage, run.status, run.start_time, run.end_time, run.input_count, run.output_count, json.dumps(run.to_dict())))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite register_pipeline_run error: {e}")
            return False

    def update_pipeline_run(self, run_id: str, status: str, output_count: int, error_message: Optional[str] = None) -> bool:
        try:
            cursor = self.conn.cursor()
            cursor.execute("SELECT payload FROM pipeline_runs WHERE run_id = ?", (run_id,))
            row = cursor.fetchone()
            if not row:
                return False
            run_dict = json.loads(row["payload"])
            run_dict["status"] = status
            run_dict["end_time"] = time.time()
            run_dict["output_count"] = output_count
            if error_message:
                run_dict["error_message"] = error_message
            cursor.execute("""
                UPDATE pipeline_runs SET
                    status = ?,
                    end_time = ?,
                    output_count = ?,
                    payload = ?
                WHERE run_id = ?
            """, (status, run_dict["end_time"], output_count, json.dumps(run_dict), run_id))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite update_pipeline_run error: {e}")
            return False

    def get_domain_policy(self, domain: str) -> DomainPolicy:
        cursor = self.conn.cursor()
        cursor.execute("SELECT payload FROM domain_registry WHERE domain = ?", (domain,))
        row = cursor.fetchone()
        if row:
            d = json.loads(row["payload"])
            return DomainPolicy(
                domain=d["domain"],
                trust_score=d.get("trust_score", 0.5),
                crawl_delay=d.get("crawl_delay", 1.0),
                last_crawled=d.get("last_crawled", 0.0),
                robots_txt_rules=d.get("robots_txt_rules", {})
            )
        return DomainPolicy(domain=domain)

    def update_domain_policy(self, policy: DomainPolicy) -> bool:
        try:
            cursor = self.conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO domain_registry (domain, trust_score, crawl_delay, last_crawled, payload)
                VALUES (?, ?, ?, ?, ?)
            """, (policy.domain, policy.trust_score, policy.crawl_delay, policy.last_crawled, json.dumps(policy.to_dict())))
            self.conn.commit()
            return True
        except Exception as e:
            print(f"SQLite update_domain_policy error: {e}")
            return False

    def update_domain_last_crawled(self, domain: str, last_crawled: float) -> bool:
        try:
            cursor = self.conn.cursor()
            policy = self.get_domain_policy(domain)
            policy.last_crawled = last_crawled
            return self.update_domain_policy(policy)
        except Exception as e:
            print(f"SQLite update_domain_last_crawled error: {e}")
            return False

    def list_documents(self, limit: int = 100) -> List[Dict[str, Any]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT payload FROM documents LIMIT ?", (limit,))
        return [json.loads(row["payload"]) for row in cursor.fetchall()]


# Singleton database instance factory
_db_instance = None

def get_db() -> DatabaseAdapter:
    global _db_instance
    if _db_instance is not None:
        return _db_instance

    if Config.MONGO_URI:
        print("Connecting to MongoDB Atlas...")
        try:
            _db_instance = MongoAdapter(Config.MONGO_URI, Config.MONGO_DB_NAME)
        except Exception as e:
            print(f"Failed to connect to MongoDB Atlas: {e}. Falling back to SQLite.")
            sqlite_path = Config.DATA_DIR / "wsdcs_metadata.db"
            _db_instance = SQLiteAdapter(str(sqlite_path))
    else:
        print("MONGO_URI not configured. Using local SQLite fallback for metadata store.")
        sqlite_path = Config.DATA_DIR / "wsdcs_metadata.db"
        _db_instance = SQLiteAdapter(str(sqlite_path))
        
    return _db_instance
