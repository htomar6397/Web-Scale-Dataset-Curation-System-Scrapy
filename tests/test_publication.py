import pytest
import pandas as pd
from wsdcs.publication.hf_publisher import DatasetPublisher
from wsdcs.config import Config

def test_split_compilation():
    publisher = DatasetPublisher("v_test")
    
    # Create mock dataset
    data = []
    for i in range(100):
        data.append({
            "text": f"Document text content number {i}",
            "url": f"https://example.com/doc_{i}",
            "language": "en" if i % 2 == 0 else "fr",
            "quality_score": 0.85,
            "content_hash": f"hash_{i}",
            "crawl_timestamp": 1234567.89,
            "dataset_version": "v_test"
        })
        
    df = pd.DataFrame(data)
    splits = publisher.compile_splits(df, train_ratio=0.8, val_ratio=0.1)
    
    assert len(splits["train"]) == 80
    assert len(splits["validation"]) == 10
    assert len(splits["test"]) == 10
    
    # Check that splits partitions contain unique elements and cover everything
    combined = pd.concat([splits["train"], splits["validation"], splits["test"]])
    assert len(combined) == 100
    assert combined["url"].nunique() == 100

def test_dataset_card_generation():
    publisher = DatasetPublisher("v_test")
    df = pd.DataFrame([
        {"url": "http://example.com/1", "language": "en"},
        {"url": "http://example.com/2", "language": "en"},
        {"url": "http://foo.com/3", "language": "fr"},
    ])
    splits = {"train": df, "validation": pd.DataFrame(), "test": pd.DataFrame()}
    card = publisher.generate_dataset_card(df, splits)
    
    assert "v_test" in card
    assert "Language Distribution" in card
    assert "example.com" in card
    assert "foo.com" in card
