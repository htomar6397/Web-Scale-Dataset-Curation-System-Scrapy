import pytest
import shutil
import tempfile
from pathlib import Path
from wsdcs.config import Config
from wsdcs.storage.mongo_client import SQLiteAdapter, _db_instance
import wsdcs.storage.mongo_client as mc

@pytest.fixture(scope="session", autouse=True)
def setup_test_config():
    # Create temp folders for data
    temp_dir = Path(tempfile.mkdtemp(prefix="wsdcs_test_"))
    
    # Backup original folders
    orig_raw = Config.RAW_DIR
    orig_cleaned = Config.CLEANED_DIR
    orig_gold = Config.GOLD_DIR
    orig_publish = Config.PUBLISH_DIR
    
    # Reconfigure Config directories to temp folder paths
    Config.RAW_DIR = temp_dir / "raw"
    Config.CLEANED_DIR = temp_dir / "cleaned"
    Config.GOLD_DIR = temp_dir / "gold"
    Config.PUBLISH_DIR = temp_dir / "publish"
    
    for d in [Config.RAW_DIR, Config.CLEANED_DIR, Config.GOLD_DIR, Config.PUBLISH_DIR]:
        d.mkdir(parents=True, exist_ok=True)
        
    # Standardize ingestion thresholds for tests to bypass local .env edits
    Config.BOILERPLATE_RATIO_THRESHOLD = 0.15
    Config.MIN_TOKEN_COUNT = 100
    Config.LANG_CONFIDENCE_THRESHOLD = 0.85
        
    # Inject SQLite Memory Database for testing to bypass MongoDB Atlas check
    test_db = SQLiteAdapter(":memory:")
    mc._db_instance = test_db
    
    yield
    
    # Cleanup temp dirs
    shutil.rmtree(temp_dir)
    # Restore db instance cache
    mc._db_instance = None
