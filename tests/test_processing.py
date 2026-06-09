import pytest
from wsdcs.processing.dedup import LSHDeduplicator
from wsdcs.processing.scoring import QualityScorer, SimplePerplexityModel

def test_lsh_deduplication():
    dedup = LSHDeduplicator(threshold=0.80)
    
    text1 = "This is a very unique document containing interesting facts about computer science and machine learning."
    text2 = "This is a very unique document containing interesting facts about computer science and machine learning."  # Exact duplicate
    text3 = "This is a very unique document containing interesting facts about computer science and machine learning and AI."  # Near duplicate
    text4 = "Completely different content about gardening and farming flowers in the spring."  # Unique

    docs = [
        {"url": "http://1", "content_hash": "h1", "text": text1},
        {"url": "http://2", "content_hash": "h1", "text": text2},
        {"url": "http://3", "content_hash": "h3", "text": text3},
        {"url": "http://4", "content_hash": "h4", "text": text4}
    ]
    
    domain_trust = {"1": 0.8, "2": 0.5, "3": 0.5, "4": 0.5}
    results = dedup.deduplicate_batch(docs, domain_trust)
    
    # Organize by URL for testing
    res_dict = {d["url"]: d for d in results}
    
    # http://1 should be canonical
    assert res_dict["http://1"]["dedupe_status"] == "canonical"
    
    # http://2 is exact duplicate
    assert res_dict["http://2"]["dedupe_status"] == "exact_duplicate"
    
    # http://3 is near duplicate
    assert res_dict["http://3"]["dedupe_status"] == "near_duplicate"
    
    # http://4 is unique canonical
    assert res_dict["http://4"]["dedupe_status"] == "canonical"

def test_quality_scorer():
    scorer = QualityScorer()
    
    # 1. Lexical Diversity
    text_diverse = "This is an example sentence featuring various vocabulary terms to show lexical diversity."
    text_repetitive = "This is this is this is this is this is this is this is this is this is this is."
    assert scorer.lexical_diversity(text_diverse) > scorer.lexical_diversity(text_repetitive)
    
    # 2. PII Check
    clean_text = "Standard text with no sensitive data."
    pii_text = "My email is test@domain.com, call me at 123-456-7890. SSN 123-45-6789. Card 1234-5678-9012-3456."
    
    blocked_clean, ratio_clean = scorer.check_pii_density(clean_text)
    assert not blocked_clean
    assert ratio_clean == 0.0
    
    blocked_pii, ratio_pii = scorer.check_pii_density(pii_text)
    assert blocked_pii
    assert ratio_pii > 0.02

def test_perplexity_model():
    model = SimplePerplexityModel()
    natural_text = "the of and to a in is it you that"
    scrambled_text = "qwrtyuiopasdfghjklzxcvbnm repeating repeating repeating repeating"
    
    # Lower perplexity = higher unigram probability = higher score
    assert model.get_score(natural_text) > model.get_score(scrambled_text)
