# Software Requirements Specification (SRS)
## Web-Scale Dataset Curation System (WSDCS)

| Document Info | Value |
|---|---|
| **Version** | v1.0 |
| **Status** | Approved |
| **Domain** | MLOps / Data Engineering |
| **PRD Reference** | [PRD.md](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/prd.md) |
| **Classification** | Internal / Confidential |

---

## 1. Introduction & Product Scope

The Web-Scale Dataset Curation System (WSDCS) is a production-grade, end-to-end data engineering platform designed to crawl, extract, process, deduplicate, score, and publish web-scale datasets. The primary objective is to build a reliable, auditable, and automated pipeline that transforms raw, unorganized web content into clean, high-quality, training-ready corpora compatible with the Hugging Face Datasets ecosystem.

---

## 2. Functional Requirements (FR)

### 2.1 Web Acquisition Layer (Scrapy Cluster)

*   **FR-ACQ-001: Distributed Crawling**  
    The crawler must support distributed spider execution using Scrapy, handling over 1,000 concurrent domains per crawling node.
*   **FR-ACQ-002: Politeness & Throttling**  
    The crawler must enforce rate-limiting rules:
    *   Minimum per-domain delay of 1.0 second by default (configurable per eTLD+1).
    *   Maximum concurrent requests per domain.
    *   Exponential backoff on receiving HTTP status codes `429` (Too Many Requests) and `503` (Service Unavailable).
*   **FR-ACQ-003: Robots.txt Compliance**  
    The crawler must parse and respect `robots.txt` rules for all crawled domains, with override capabilities reserved only for explicitly allowlisted domains.
*   **FR-ACQ-004: Distributed URL Deduplication**  
    Before fetching, URLs must be checked against a distributed Bloom filter. The filter must maintain a false positive rate $< 0.1\%$ for up to 10 billion items.
*   **FR-ACQ-005: Crawl Boundaries**  
    The crawler must enforce crawl scope restrictions based on:
    *   Allowed domains (whitelist).
    *   Disallowed domains (blacklist).
    *   Regex URL patterns.
    *   Maximum link depth.
    *   Allowed MIME types (e.g., `text/html`, `application/pdf`).
*   **FR-ACQ-006: Resilience & Failover**  
    Spider state must be persisted dynamically. If a crawl node fails, the crawler must resume execution from its last state without re-fetching completed URLs.
*   **FR-ACQ-007: Outbound IP Rotation**  
    All crawling requests must route through a pool of residential proxies with IP rotation on each request or request block.

### 2.2 Content Extraction Layer (BeautifulSoup)

*   **FR-EXT-001: DOM Parsing**  
    Raw HTML documents must be parsed using `BeautifulSoup4` with `lxml` as the primary backend (falling back to `html.parser` for malformed HTML).
*   **FR-EXT-002: Main Content Extraction**  
    The extraction pipeline must strip away ads, headers, footers, sidebars, navigation bars, and boilerplate text, retaining only the primary article/document text.
*   **FR-EXT-003: Metadata Extraction**  
    For each document, the following structured fields must be extracted:
    *   Document Title
    *   Author Name(s)
    *   Publication / Last-Modified Date
    *   Canonical URL
    *   Open Graph tags and Schema.org microdata (if present)
*   **FR-EXT-004: Encoding Normalization**  
    Document bytes must be normalized to UTF-8 using `charset-normalizer`. Non-UTF-8 characters must be cleaned or dropped.
*   **FR-EXT-005: Language Identification**  
    The pipeline must run language identification on extracted text using `fastText` (compact model) with a fallback to `langdetect`. Documents must be tagged with their ISO 639-1 language code.
*   **FR-EXT-006: Extraction Quality Gates**  
    Extracted text must pass three gate conditions before ingestion:
    *   **Length Check:** Extracted text must have at least 100 tokens.
    *   **Boilerplate Ratio:** (Extracted Plain Text size / Raw HTML size) must be $> 15\%$.
    *   **Language Confidence:** Language detection confidence score must be $\ge 0.85$.
*   **FR-EXT-007: Semantic Table Extraction**  
    HTML tables must be parsed and represented in JSON format, retaining row/column index mapping and header names.

### 2.3 Distributed Processing Layer (Apache Spark)

*   **FR-PRC-001: Exact Deduplication**  
    The processing engine must compute a SHA-256 hash (`content_hash`) of the normalized extracted text. Spark must drop exact duplicates across the corpus.
*   **FR-PRC-002: Near-Duplicate Detection (MinHash LSH)**  
    The engine must implement MinHash LSH deduplication:
    *   Text tokenized into sliding character 5-grams (shingles).
    *   Jaccard similarity threshold set to $0.80$ (configurable via Hydra configurations).
    *   Identified near-duplicates logged, and a canonical document elected.
*   **FR-PRC-003: Cross-Domain Canonicalization**  
    For duplicate documents crawled from different sources (e.g., news syndicates, press releases), the engine must retain the document from the domain with the highest domain trust score.
*   **FR-PRC-004: Quality Scoring Engine**  
    Each document must be scored $Q \in [0, 1]$ based on a weighted sum of:
    *   Perplexity Score ($25\%$, using a KenLM 5-gram model).
    *   Lexical Diversity ($20\%$, Type-Token Ratio).
    *   Structural Integrity ($20\%$, Sentence boundary and paragraph ratio checks).
    *   Domain Trust Score ($15\%$, Reputation index).
    *   Harmful Content Score ($10\%$, NSFW/PII/hate speech classifiers).
    *   Freshness Bonus ($10\%$, crawl time vs modification date).
*   **FR-PRC-005: Delta Lake Storage**  
    Processed data must be written to Delta Lake format to support ACID transactions, schema enforcement, and time-travel querying.

### 2.4 Provenance & Metadata Store (MongoDB)

*   **FR-MET-001: Ingestion & Lineage Auditing**  
    Every processed document must have a record in MongoDB detailing its lineage (source URL, crawl timestamp, raw HTML storage location, applied quality scores, deduplication logs, and target dataset version).
*   **FR-MET-002: Change Data Capture (CDC)**  
    The database must support MongoDB Change Streams to alert downstream processing engines of completed extractions.
*   **FR-MET-003: Search & Compliance Audits**  
    MongoDB Atlas Search must index document URLs, metadata, and crawl details to support sub-100ms lookup times for compliance audits.
*   **FR-MET-004: Lifecycle Management**  
    *   Document metadata and lineage must be retained for 24 months.
    *   Unique `content_hash` entries must be stored indefinitely to prevent re-crawling blacklisted/deleted content.

### 2.5 Dataset Publication (Hugging Face Datasets)

*   **FR-PUB-001: Parquet Formatting**  
    The publication pipeline must output curated datasets as Arrow/Parquet shards, compressed to exactly 1 GB per shard by default.
*   **FR-PUB-002: Automatic Dataset Card Generation**  
    For each dataset version, a Hugging Face `README.md` must be generated automatically, outlining:
    *   Total document counts and size.
    *   Language distributions and domain counts.
    *   Quality filters and thresholds applied.
    *   Crawl dates and version history.
*   **FR-PUB-003: Split Configurations**  
    The publisher must divide the corpus into `train`, `validation`, and `test` splits based on configurable ratios, with stratification by language and domain.
*   **FR-PUB-004: Hugging Face Hub Integration**  
    The publisher must push datasets directly to a private or public Hugging Face repository, signed with organization-scoped API tokens from HashiCorp Vault.
*   **FR-PUB-005: Streaming API Compatibility**  
    Dataset structure must support the Hugging Face Streaming API (`datasets.load_dataset(..., streaming=True)`).

---

## 3. Non-Functional Requirements (NFR)

### 3.1 Performance & Throughput (NFR-PERF)

*   **NFR-PERF-001: Crawl Rate**  
    The acquisition layer must scale to sustain crawling $> 50$ million documents per day.
*   **NFR-PRC-002: Spark Throughput**  
    The distributed compute layer must process, deduplicate, and score $1$ billion documents in less than 24 hours.
*   **NFR-MET-003: Query Performance**  
    p99 read query response time for document provenance lookups must be $< 100$ milliseconds.
*   **NFR-PUB-004: End-to-End SLA**  
    The elapsed time from raw crawl initiation to a published Hugging Face dataset version must be $< 48$ hours for a standard batch size of 500 million documents.

### 3.2 Scalability & Resource Management (NFR-SCAL)

*   **NFR-SCAL-001: Autoscaling Workers**  
    Scrapy crawling pods must autoscale on Kubernetes between 10 and 50 nodes based on target URL queue sizes.
*   **NFR-SCAL-002: Spark Worker Autoscaling**  
    The Spark cluster must scale between 10 and 100 instances on demand, utilizing Kubernetes Spark Operator.
*   **NFR-SCAL-003: Storage Autoscaling**  
    The backend must leverage cloud-native object storage (S3/GCS) with automated transition rules to Intelligent-Tiering to control storage costs.

### 3.3 Security, Privacy & Auditing (NFR-SEC)

*   **NFR-SEC-001: Encrypted Communication**  
    All internal service communication must utilize mTLS (TLS 1.3 minimum).
*   **NFR-SEC-002: Secret Ingestion**  
    No secrets or API keys (e.g., Hugging Face tokens, Proxy credentials, MongoDB URIs) may be hardcoded. They must be fetched dynamically from HashiCorp Vault.
*   **NFR-SEC-003: Database Authentication**  
    MongoDB connection must use x.509 client certificates instead of username/password.
*   **NFR-SEC-004: PII Scrubbing**  
    The processing layer must detect and flag documents containing Personally Identifiable Information (PII) like phone numbers, physical addresses, emails, and credit card numbers. If density exceeds 2% of document tokens, the document must be blocked from publication.

### 3.4 Regulatory Compliance (NFR-COMP)

*   **NFR-COMP-001: GDPR/CCPA Erasure (Right to be Forgotten)**  
    The system must support immediate document removal request processing:
    *   Requested URL or content hashes must be added to a MongoDB blacklist.
    *   A Delta Lake deletion job must run to purge the data from storage.
    *   Hugging Face repository versions must be updated to reflect the deletion within 72 hours.
*   **NFR-COMP-002: Provenance Auditing**  
    The metadata store must provide complete cryptographic audit trails showing the origin, modification timestamps, extraction settings, and publishing details for every document in the system.
