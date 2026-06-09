# Technical Architecture & Specification Document
## Web-Scale Dataset Curation System (WSDCS)

| Document Info | Value |
|---|---|
| **Version** | v1.0 |
| **Status** | Approved |
| **Domain** | MLOps / Data Engineering |
| **PRD Reference** | [PRD.md](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/prd.md) |
| **SRS Reference** | [requirement.md](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/requirement.md) |

---

## 1. System Architecture

The WSDCS architecture uses a decoupled, event-driven architecture designed for high throughput, data immutability, and transactional reliability.

```mermaid
graph TD
    subgraph Stage 1: Acquisition
        A[Scrapy Distributed Spiders] -->|1. Write Raw HTML + Meta| B[(S3 / GCS Raw Bucket)]
        A -->|2. Check/Write Domain Policies| C[(MongoDB Atlas)]
    end

    subgraph Stage 2: Extraction
        B -->|3. Object Created Event| D[BeautifulSoup Parser Fleet]
        D -->|4. Store Extracted Text & Schema| B2[(S3 / GCS Cleaned Bucket)]
        D -->|5. Write Lineage & Metadata| C
    end

    subgraph Stage 3: Processing & Scoring
        B2 -->|6. Load Delta Tables| E[Apache Spark Cluster]
        C -->|7. Query Metadata/Sync Status| E
        E -->|8. Deduplicate MinHash LSH| E
        E -->|9. Apply Quality Filters & Score| E
        E -->|10. Write ACID Transactions| F[(Delta Lake - S3/GCS)]
    end

    subgraph Stage 4: Publication & Hub Ingestion
        F -->|11. Load Versioned Delta Splits| G[Hugging Face Publish Job]
        G -->|12. Push Arrow/Parquet Shards| H[Hugging Face Hub Repositories]
    end

    subgraph Core Utilities
        I[HashiCorp Vault] -->|Secrets Injection| A & D & E & G
        J[Prometheus & Grafana] -.->|Metrics Scraping| A & D & E
    end

    style A fill:#ffe6cc,stroke:#d79b00,stroke-width:2px
    style D fill:#dae8fc,stroke:#6c8ebf,stroke-width:2px
    style E fill:#d5e8d4,stroke:#82b366,stroke-width:2px
    style G fill:#f8cecc,stroke:#b85450,stroke-width:2px
    style C fill:#e1d5e7,stroke:#9673a6,stroke-width:2px
```

---

## 2. Technology Stack & Details

The platform integrates standard open-source tools configured for web-scale workloads:

### 2.1 Web Crawling (Scrapy)
*   **Version:** Scrapy 2.11.x (built on Twisted asynchronous network library).
*   **Storage Layer:** Distributed spiders saving to object storage via custom S3 pipelines.
*   **Middlewares:**
    *   `HttpProxyMiddleware`: Custom rotating proxy handler with proxy authentication.
    *   `RobotsTxtMiddleware`: Custom robust robots parser.
    *   `BloomFilterMiddleware`: Connected to a shared Redis cluster hosting Bloom filters for fast URL checking.

### 2.2 Content Parser (BeautifulSoup4)
*   **Version:** `beautifulsoup4` 4.12.x + `lxml` 5.1.x parser engine.
*   **Encoding:** `charset-normalizer` to detect and decode character formats (such as Shift_JIS, ISO-8859-1) to UTF-8.
*   **Parsing Strategy:** Readability-based parser algorithm that parses DOM tree density to exclude elements matching `.ad, nav, footer, header, #sidebar, .comment`.

### 2.3 Distributed Compute (Apache Spark & PySpark)
*   **Version:** Apache Spark 3.5.x.
*   **Configuration:** Configured with Delta Lake 3.x core packages.
*   **Execution Model:** Runs on Kubernetes (managed using Spark-on-K8s Operator) or AWS EMR.
*   **Languages:** PySpark (Python API) for integration with ML models, and Scala code components for computationally heavy parts of MinHash generation.

### 2.4 Metadata & Provenance Store (MongoDB Atlas)
*   **Version:** MongoDB 7.0 Enterprise.
*   **Storage Engine:** WiredTiger with Snappy compression.
*   **Deployment:** 3-Node Replica Set (Primary-Secondary-Secondary) with multi-region replication.
*   **Integrations:** Atlas Search indexes enabled on metadata collections for text queries and audits. Change streams enabled for pipeline stage triggering.

### 2.5 Storage Layer (Delta Lake & S3/GCS)
*   **Version:** Delta Lake 3.x.
*   **Data Lake Layout:**
    *   `s3://wsdcs-archive/raw/`: Compressed raw crawling outputs (WARC format).
    *   `s3://wsdcs-archive/cleaned/`: Clean extracted text in Parquet format.
    *   `s3://wsdcs-archive/gold/`: Deduplicated and scored final dataset splits.

---

## 3. Data Processing & Algorithm Specifications

### 3.1 MinHash LSH Deduplication

To find near-duplicate documents at scale:
1.  **Shingling:** Documents are split into overlapping character 5-grams:
    $$\text{Shingles}(D) = \{ s \mid s \text{ is a 5-character substring of } D \}$$
2.  **MinHashing:** The set of shingles is hashed using $N = 128$ distinct hash functions to generate a MinHash signature vector:
    $$\text{Signature}(D) = [\min(h_1(s)), \min(h_2(s)), \dots, \min(h_N(s))]$$
3.  **Locality-Sensitive Hashing (LSH):** The signature matrix is divided into $b = 16$ bands, with $r = 8$ rows per band. Documents that match in at least one band are treated as candidate duplicate pairs.
4.  **Verification:** Candidate pairs are verified against the Jaccard similarity threshold:
    $$J(D_1, D_2) = \frac{|D_1 \cap D_2|}{|D_1 \cup D_2|} \ge 0.80$$

### 3.2 Composite Quality Scoring Algorithm

The composite score $Q$ is computed for each document as:

$$Q = 0.25 \cdot S_{\text{perplexity}} + 0.20 \cdot S_{\text{diversity}} + 0.20 \cdot S_{\text{structure}} + 0.15 \cdot S_{\text{trust}} + 0.10 \cdot S_{\text{safety}} + 0.10 \cdot S_{\text{freshness}}$$

#### Details of Component Scores:
*   **Perplexity Score ($S_{\text{perplexity}}$):**  
    Evaluated using KenLM on a Wikipedia-trained 5-gram language model.
    $$S_{\text{perplexity}} = \max\left(0, 1 - \frac{\text{Perplexity}(D)}{\text{MaxAllowedPerplexity}}\right)$$
*   **Lexical Diversity ($S_{\text{diversity}}$):**  
    Calculated as the Type-Token Ratio (TTR) over a sliding window of 500 tokens.
    $$TTR = \frac{\text{Unique Tokens}}{\text{Total Tokens}}$$
*   **Structural Integrity ($S_{\text{structure}}$):**  
    Penalizes layouts that are not narrative (such as lists, menus, or code chunks). Calculated using sentence/paragraph end-punctuation density.
*   **Domain Trust Score ($S_{\text{trust}}$):**  
    A static reputation score lookup from MongoDB, calculated using backlink metadata metrics.
*   **Safety Score ($S_{\text{safety}}$):**  
    Derived from hate-speech/NSFW classification models, outputting $0$ if blocked, else $1 - \text{ClassifierConfidence}$.
*   **Freshness ($S_{\text{freshness}}$):**  
    Decay function based on difference between crawl date and last modification date.

---

## 4. Deployment & Infrastructure Architecture

### 4.1 Deployment Environment
*   **Orchestration Engine:** Kubernetes (AWS EKS or GCP GKE v1.28+).
*   **Helm Charts:** Deployment of services is managed via Helm v3 charts.
*   **External Service Integrations:** MongoDB Atlas (managed database), HashiCorp Vault (secrets), Hugging Face Hub.

### 4.2 Auto-scaling Policies

*   **Crawling Fleet:** Scaled based on custom Kubernetes metrics (e.g., number of outstanding URLs in Redis crawl queue).
    *   Minimum Pods: 10
    *   Maximum Pods: 50
    *   Target: 2,000 URLs in queue per crawling pod.
*   **Spark Workers:** Spark-on-K8s dynamic allocation enabled.
    *   Min Workers: 10
    *   Max Workers: 100
    *   Resource Allocation: 32 vCPUs and 128 GB RAM per worker node.

---

## 5. Security & Compliance Architecture

### 5.1 Secrets Management & mTLS
*   **HashiCorp Vault Integration:** The Kubernetes pods inject Vault secrets as env variables at container start-up using Vault Agent Injector.
*   **Service Mesh:** Istio Service Mesh enforces mTLS between all system microservices.

### 5.2 GDPR Right-to-Erasure Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Legal as Compliance Officer
    participant API as Compliance API
    participant DB as MongoDB Atlas
    participant Spark as Spark Cleanup Job
    participant HF as Hugging Face Hub

    Legal->>API: Submit URL or content_hash for erasure
    API->>DB: Add hash to `erasure_blacklist`
    API->>DB: Mark status in `documents` as "pending_erasure"
    API-->>Legal: Return Request ID (acknowledged)
    
    loop Every 24 Hours
        Spark->>DB: Query "pending_erasure" records
        Spark->>Spark: Read Delta Lake table & filter blacklisted hashes
        Spark->>Spark: Re-write Delta partitions (GDPR compliant overwrite)
        Spark->>HF: Push updated dataset splits to Hub (git commit/force update)
        Spark->>DB: Update status to "erased" in `documents`
    end
```

### 5.3 PII Filtration (PySpark Stage)
*   **PII Check:** The pipeline integrates a custom transformer utilizing regex and Presidio Analyzer.
*   **Execution:** Executed during the Spark preprocessing pipeline.
*   **Result:** Documents containing names, email addresses, credit cards, or physical addresses that exceed $2\%$ of total word count are marked as `pii_violation` and excluded from publication datasets.
