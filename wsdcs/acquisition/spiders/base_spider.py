import scrapy
from scrapy.spiders import CrawlSpider, Rule
from scrapy.linkextractors import LinkExtractor
from wsdcs.config import Config
import time

class WSDCSSpider(scrapy.Spider):
    name = "wsdcs_spider"

    def __init__(self, start_urls=None, allowed_domains=None, *args, **kwargs):
        super(WSDCSSpider, self).__init__(*args, **kwargs)
        if isinstance(start_urls, str):
            self.start_urls = [u.strip() for u in start_urls.split(",") if u.strip()]
        else:
            self.start_urls = start_urls or ["http://quotes.toscrape.com", "https://news.ycombinator.com"]
        if allowed_domains:
            self.allowed_domains = allowed_domains
        else:
            # Deriving allowed domains from start_urls
            from urllib.parse import urlparse
            self.allowed_domains = list(set(urlparse(url).netloc for url in self.start_urls))

    def parse(self, response, **kwargs):
        # Record raw HTML crawl output
        yield {
            "url": response.url,
            "html": response.text,
            "status": response.status,
            "headers": {k.decode('utf-8', errors='ignore'): [v.decode('utf-8', errors='ignore') for v in val] for k, val in response.headers.items()},
            "crawl_timestamp": time.time(),
            "depth": response.meta.get("depth", 0)
        }

        # Follow links recursively up to max depth
        current_depth = response.meta.get("depth", 0)
        if current_depth < Config.CRAWL_MAX_DEPTH:
            # Extract links
            extractor = LinkExtractor(allow_domains=self.allowed_domains)
            links = extractor.extract_links(response)
            for link in links:
                yield scrapy.Request(
                    url=link.url,
                    callback=self.parse,
                    meta={"depth": current_depth + 1}
                )
