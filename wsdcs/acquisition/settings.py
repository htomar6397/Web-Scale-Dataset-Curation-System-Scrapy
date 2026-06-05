from wsdcs.config import Config

BOT_NAME = "wsdcs_bot"

SPIDER_MODULES = ["wsdcs.acquisition.spiders"]
NEWSPIDER_MODULE = "wsdcs.acquisition.spiders"

# Crawl responsibly by identifying yourself (and your website) on the user-agent
USER_AGENT = "WSDCS-Bot/1.0 (+http://soket.ai/bot)"

# Respect robots.txt rules
ROBOTSTXT_OBEY = False  # Checked by our custom RobotsTxtMiddleware

# Politeness configurations
CONCURRENT_REQUESTS = Config.CRAWL_CONCURRENT_REQUESTS
DOWNLOAD_DELAY = Config.CRAWL_POLITENESS_DELAY

# Configure item pipelines
ITEM_PIPELINES = {
    "wsdcs.acquisition.pipelines.WSDCSPipeline": 300,
}

# Configure downloader middlewares
DOWNLOADER_MIDDLEWARES = {
    "wsdcs.acquisition.middlewares.BloomFilterMiddleware": 100,
    "wsdcs.acquisition.middlewares.ProxyRotationMiddleware": 200,
    "wsdcs.acquisition.middlewares.RobotsTxtMiddleware": 300,
}

# Disable cookies (enabled by default)
COOKIES_ENABLED = False

# Enable and configure the AutoThrottle extension (dynamic delay adjusting)
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1.0
AUTOTHROTTLE_MAX_DELAY = 10.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 1.0

# Enable showing log in console
LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"
