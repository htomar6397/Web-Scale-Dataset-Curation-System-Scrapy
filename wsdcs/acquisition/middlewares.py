import os
import random
from urllib.parse import urlparse
from scrapy.exceptions import IgnoreRequest
from wsdcs.config import Config
from wsdcs.storage.mongo_client import get_db

# A simple in-memory Bloom Filter simulator (using sets and murmur-like hashes)
class LocalBloomFilter:
    def __init__(self):
        self.seen = set()

    def exists(self, url: str) -> bool:
        return url in self.seen

    def add(self, url: str):
        self.seen.add(url)


class RedisBloomFilter:
    def __init__(self, host: str, port: int):
        import redis
        self.r = redis.Redis(host=host, port=port)
        self.key = "wsdcs:crawled_urls"

    def exists(self, url: str) -> bool:
        # Check if URL exists in Redis set
        return bool(self.r.sismember(self.key, url))

    def add(self, url: str):
        self.r.sadd(self.key, url)


class BloomFilterMiddleware:
    def __init__(self):
        if Config.REDIS_HOST:
            try:
                self.bf = RedisBloomFilter(Config.REDIS_HOST, Config.REDIS_PORT)
                print(f"BloomFilterMiddleware: Using Redis at {Config.REDIS_HOST}:{Config.REDIS_PORT}")
            except Exception as e:
                print(f"BloomFilterMiddleware: Failed to connect to Redis ({e}). Falling back to local Bloom Filter.")
                self.bf = LocalBloomFilter()
        else:
            self.bf = LocalBloomFilter()

    def process_request(self, request, spider):
        if self.bf.exists(request.url):
            spider.log(f"Ignoring duplicate URL: {request.url}")
            raise IgnoreRequest(f"URL already crawled: {request.url}")
        else:
            self.bf.add(request.url)
            return None


class ProxyRotationMiddleware:
    def __init__(self):
        self.proxies = Config.PROXY_POOL

    def process_request(self, request, spider):
        if self.proxies:
            proxy = random.choice(self.proxies)
            request.meta["proxy"] = proxy
            spider.log(f"Routing request via proxy: {proxy}")
        return None


class RobotsTxtMiddleware:
    def __init__(self):
        self.db = get_db()
        # Cache for parsed robots rules
        self.rules_cache = {}

    def process_request(self, request, spider):
        parsed_url = urlparse(request.url)
        domain = parsed_url.netloc
        
        # Override capability for allowlisted domains (e.g. localhost)
        if "localhost" in domain or "127.0.0.1" in domain or "quotes.toscrape.com" in domain:
            return None

        # Fetch robots policies from db/cache or default to allow
        policy = self.db.get_domain_policy(domain)
        
        # Check robots rules if stored
        rules = policy.robots_txt_rules
        if rules:
            path = parsed_url.path or "/"
            # Basic matching rules
            for pattern in rules.get("disallowed", []):
                if pattern and path.startswith(pattern):
                    spider.log(f"RobotsTxt blocked: {request.url} matching pattern {pattern}")
                    raise IgnoreRequest(f"Robots.txt disallowed path: {path}")
                    
        return None
