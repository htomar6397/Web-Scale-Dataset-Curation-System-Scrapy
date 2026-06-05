import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env if present
env_path = Path(__file__).resolve().parents[1] / '.env'
load_dotenv(dotenv_path=env_path)

class Config:
    # Directories
    BASE_DIR = Path(__file__).resolve().parents[1]
    DATA_DIR = BASE_DIR / "data"
    RAW_DIR = DATA_DIR / "raw"
    CLEANED_DIR = DATA_DIR / "cleaned"
    GOLD_DIR = DATA_DIR / "gold"
    PUBLISH_DIR = DATA_DIR / "publish"
    
    # Ensure directories exist
    for d in [DATA_DIR, RAW_DIR, CLEANED_DIR, GOLD_DIR, PUBLISH_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # General
    ENGINE_TYPE = os.getenv("ENGINE_TYPE", "local").lower()  # 'local' or 'spark'
    
    # Ingestion Thresholds
    BOILERPLATE_RATIO_THRESHOLD = float(os.getenv("BOILERPLATE_RATIO_THRESHOLD", "0.15").strip())
    MIN_TOKEN_COUNT = int(os.getenv("MIN_TOKEN_COUNT", "100").strip())
    LANG_CONFIDENCE_THRESHOLD = float(os.getenv("LANG_CONFIDENCE_THRESHOLD", "0.85").strip())
    
    # MongoDB
    MONGO_URI = os.getenv("MONGO_URI", "").strip()
    MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "wsdcs_dev").strip()
    
    # Redis
    REDIS_HOST = os.getenv("REDIS_HOST", "").strip()
    REDIS_PORT = int(os.getenv("REDIS_PORT", "6379").strip() or 6379)
    
    # Hugging Face
    HF_TOKEN = os.getenv("HF_TOKEN", "").strip()
    HF_ORG_OR_USER = os.getenv("HF_ORG_OR_USER", "").strip()
    
    # Scrapy Settings
    CRAWL_MAX_DEPTH = int(os.getenv("CRAWL_MAX_DEPTH", "3").strip())
    CRAWL_POLITENESS_DELAY = float(os.getenv("CRAWL_POLITENESS_DELAY", "1.0").strip())
    CRAWL_CONCURRENT_REQUESTS = int(os.getenv("CRAWL_CONCURRENT_REQUESTS", "16").strip())
    
    # Proxies
    proxies_raw = os.getenv("PROXY_POOL_URLS", "").strip()
    PROXY_POOL = [p.strip() for p in proxies_raw.split(",") if p.strip()] if proxies_raw else []

    @classmethod
    def print_summary(cls):
        print("=== WSDCS Configuration Summary ===")
        print(f"Engine Type: {cls.ENGINE_TYPE}")
        print(f"MongoDB URI: {'Configured (Masked)' if cls.MONGO_URI else 'Not Configured (Using Mock Fallback)'}")
        print(f"Redis Host: {'Configured' if cls.REDIS_HOST else 'Not Configured (Using In-Memory Fallback)'}")
        print(f"Hugging Face Hub: {'Configured' if cls.HF_TOKEN else 'Not Configured (Local Shards Only)'}")
        print(f"Crawl Depth: {cls.CRAWL_MAX_DEPTH}, Politeness: {cls.CRAWL_POLITENESS_DELAY}s")
        print(f"Proxies Count: {len(cls.PROXY_POOL)}")
        print("===================================")
