import pytest
import pandas as pd
from fastapi.testclient import TestClient
from wsdcs.compliance.app import app
from wsdcs.compliance.erasure import GDPRCleanupJob
from wsdcs.storage.mongo_client import get_db
from wsdcs.config import Config

@pytest.fixture
def api_client():
    return TestClient(app)

def test_erasure_workflow(api_client):
    db = get_db()
    
    # 1. Submit erasure request via API
    url_to_delete = "https://example.com/delete-me"
    res = api_client.post("/compliance/erasure", json={"value": url_to_delete})
    assert res.status_code == 200
    assert res.json()["status"] == "pending_cleanup"
    
    # Check if value was written to db blacklist
    blacklist = db.get_erasure_blacklist()
    assert url_to_delete in blacklist

def test_erasure_parquet_purging():
    db = get_db()
    url_to_purge = "https://example.com/purge-me"
    db.add_to_erasure_blacklist(url_to_purge)

    # Write a mock Parquet gold file containing the target url
    gold_df = pd.DataFrame([
        {"url": "https://example.com/keep-me", "content_hash": "h1", "text": "Keep text"},
        {"url": url_to_purge, "content_hash": "h2", "text": "Purge text"},
    ])
    
    gold_file = Config.GOLD_DIR / "v_test_gold.parquet"
    gold_df.to_parquet(gold_file, index=False)
    
    # Run GDPR purge job
    job = GDPRCleanupJob()
    res = job.run_purge()
    
    assert res["removed_count"] == 1
    
    # Read back gold parquet and verify it was overwritten and purged
    purged_df = pd.read_parquet(gold_file)
    assert len(purged_df) == 1
    assert purged_df.iloc[0]["url"] == "https://example.com/keep-me"
