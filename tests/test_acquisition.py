import pytest
from scrapy.http import Request
from scrapy.exceptions import IgnoreRequest
from wsdcs.acquisition.middlewares import BloomFilterMiddleware, RobotsTxtMiddleware, LocalBloomFilter
from wsdcs.storage.mongo_client import get_db
from wsdcs.storage.models import DomainPolicy

class DummySpider:
    def log(self, msg):
        pass

def test_local_bloom_filter():
    bf = LocalBloomFilter()
    url = "https://example.com/page1"
    assert not bf.exists(url)
    bf.add(url)
    assert bf.exists(url)

def test_bloom_filter_middleware():
    middleware = BloomFilterMiddleware()
    # Force use of local bloom filter for test consistency
    middleware.bf = LocalBloomFilter()
    
    spider = DummySpider()
    req = Request("https://example.com/page1")
    
    # First request should pass (returns None)
    res = middleware.process_request(req, spider)
    assert res is None
    
    # Second request to same URL should raise IgnoreRequest exception
    with pytest.raises(IgnoreRequest):
        middleware.process_request(req, spider)

def test_robots_txt_middleware():
    db = get_db()
    # Register robots policy for disallowed path
    policy = DomainPolicy(
        domain="example.com",
        robots_txt_rules={"disallowed": ["/admin", "/private"]}
    )
    db.update_domain_policy(policy)
    
    middleware = RobotsTxtMiddleware()
    spider = DummySpider()
    
    # Non-blocked url
    req_allowed = Request("https://example.com/public/index.html")
    assert middleware.process_request(req_allowed, spider) is None
    
    # Blocked url
    req_blocked = Request("https://example.com/admin/login")
    with pytest.raises(IgnoreRequest):
        middleware.process_request(req_blocked, spider)
