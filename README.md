# Web-Scale Dataset Curation System (WSDCS) 🕸️

[![Python 3.12](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![Scrapy 2.11](https://img.shields.io/badge/Scrapy-2.11-green.svg)](https://scrapy.org/)
[![PySpark 3.5](https://img.shields.io/badge/PySpark-3.5-orange.svg)](https://spark.apache.org/docs/latest/api/python/index.html)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-teal.svg)](https://fastapi.tiangolo.com/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32-red.svg)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

An enterprise-grade, high-throughput data engineering pipeline designed to ingest, parse, filter, score, deduplicate, and publish clean web corpora for training Large Language Models (LLMs). WSDCS features a dual-engine architecture supporting both lightweight local processing (Pandas + DuckDB) and massive distributed computations (Apache Spark), complete with real-time GDPR Right-to-Erasure compliance.

---

## 🗺️ System Architecture

WSDCS operates as a decoupled, multi-stage processing pipeline coordinate via MongoDB metadata and Redis task parameters.

```mermaid
graph TD
    subgraph Stage 1: Data Acquisition
        A[Distributed Scrapy Spiders] -->|1. Write Raw HTML| B[(Local / S3 Raw Storage)]
        A -->|2. Log Crawl Lineage| C[(MongoDB Atlas)]
    end

    subgraph Stage 2: Extraction & Boilerplate Filter
        B -->|3. Object Load| D[BeautifulSoup DOM Parser]
        D -->|4. Strip Headers/Footers/Menus/Ads| D
        D -->|5. Write Clean Text & Tables| E[(Cleaned Storage)]
        D -->|6. Regex & Presidio PII Scan| C
    end

    subgraph Stage 3: Processing & Scoring
        E -->|7. Load Tables| F[Processing Engine: Local / Spark]
        C -->|8. Sync Metadata| F
        F -->|9. MinHash LSH Deduplication| F
        F -->|10. Composite Quality Scoring| F
        F -->|11. Exclude GDPR Blacklist & PII| F
        F -->|12. Write ACID Parquet| G[(Gold Storage)]
    end

    subgraph Stage 4: Versioning & Publication
        G -->|13. Arrow Splits Compilation| H[HF Publisher]
        H -->|14. Push Arrow/Parquet Shards| I[Hugging Face Hub]
    end
```

---

## ✨ Features

- **Distributed Web Crawler:** Asynchronous crawlers powered by Scrapy, supporting rotating proxy pools, user-agent randomization, robots.txt conformance, and depth-restricted crawling.
- **Boilerplate & Noise Removal:** BeautifulSoup4 extraction utilizing DOM-density thresholding. Automatically strips menus, sidebars, advertisements, headers, and footers, keeping only narrative text.
- **Dual Processing Engine:**
  - **Local Processing Engine:** Tailored for small/medium datasets using Pandas and DuckDB.
  - **Spark Processing Engine:** Designed for web-scale datasets using PySpark and Delta Lake tables.
- **Scalable Near-Deduplication:** MinHash Locality-Sensitive Hashing (LSH) using 128 distinct hash functions grouped into 16 bands to drop exact and near-duplicate documents with Jaccard Similarity $\ge 0.80$.
- **Multi-Factor Quality Scoring:** Employs a composite scoring heuristic based on:
  - *Perplexity* (via sliding KenLM / 5-gram models).
  - *Lexical Diversity* (Type-Token Ratio over sliding windows).
  - *Structural Integrity* (density of narrative punctuation).
  - *Domain Trust* (historical backlink weightings).
  - *Safety & Toxicity* (hate speech classifiers).
  - *Freshness* (time-decay factors).
- **GDPR Compliance Microservice:** Real-time FastAPI endpoints tracking CCPA/GDPR Right-to-Erasure requests. Retains a global erasure blacklist and executes purge runs across active parquet splits.
- **Streamlit Control Center:** Interactive frontend dashboard displaying pipeline metrics, crawling triggers, corpus queries, and compliance controls.

---

## 🛠️ Tech Stack

- **Crawling & Scraping:** Scrapy, Twisted, BeautifulSoup4, LXML, Charset Normalizer
- **Computation Engine:** PySpark 3.5.1, Delta Lake, Pandas, DuckDB, PyArrow
- **Deduplication:** Datasketch (MinHash LSH)
- **Compliance REST API:** FastAPI, Uvicorn, Requests
- **Database & Cache:** MongoDB (using PyMongo with mongomock fallback for local setups), Redis
- **Dashboard UI:** Streamlit
- **Environment & Automation:** Python-dotenv, Jinja2, PyTest

---

## 📂 Project Structure

```directory
.
├── dashboard.py             # Streamlit Dashboard Control Center
├── run.py                   # Unified CLI Entry Point
├── seed_data.py             # Seed Data Generator & Pipeline Test Tool
├── scrapy.cfg               # Scrapy Configuration
├── requirements.txt         # Package Dependencies
├── pyproject.toml           # Build and Tooling Configuration
├── pyrightconfig.json       # Type Checker Settings
├── .env.example             # Template Environment Configuration
├── wsdcs/                   # Core Pipeline Package
│   ├── config.py            # Global Application Configurations
│   ├── acquisition/         # Web Crawling Layer
│   │   ├── settings.py      # Scrapy Settings
│   │   ├── pipelines.py     # Custom JSON Saving Pipeline
│   │   ├── middlewares.py   # Rotating Proxies & Headers Middleware
│   │   └── spiders/
│   │       └── base_spider.py # Main Crawler Spider
│   ├── compliance/          # GDPR Right-to-Erasure & FastAPI Endpoint
│   │   ├── app.py           # FastAPI Web Application
│   │   └── erasure.py       # GDPR Blacklist Purge Job Logic
│   ├── extraction/          # HTML Boilerplate Filter & PII Scanner
│   │   ├── extractor.py     # BeautifulSoup DOM Parser & Metadata Extractor
│   │   └── table.py         # Markdown Table Parser
│   ├── processing/          # Deduplication & Quality Filtering Engine
│   │   ├── base.py          # Abstract Processing Engine Interface
│   │   ├── dedup.py         # MinHash LSH implementation
│   │   ├── scoring.py       # Heuristics Quality Scorer
│   │   ├── local_engine.py  # Pandas & DuckDB Implementation
│   │   └── spark_engine.py  # PySpark Implementation
│   ├── publication/         # Dataset Partitioning & HF Ingest
│   │   └── hf_publisher.py  # Splits Parquet datasets & generates cards
│   └── storage/             # MongoDB Connection Wrappers & Schema Models
│       ├── models.py        # MongoDB Document Schema Schematics
│       └── mongo_client.py  # Mongo Engine (with Mock fallback)
├── tests/                   # PyTest Suite
│   ├── conftest.py          # Shared PyTest Fixtures
│   ├── test_acquisition.py  # Crawling Tests
│   ├── test_compliance.py   # GDPR Cleanup Tests
│   ├── test_extraction.py   # Text Parsing and Table Extraction Tests
│   ├── test_processing.py   # Deduplication & Local Engine Tests
│   └── test_publication.py  # Dataset Splitter Tests
└── docs/                    # System Documentation & Specifications
    ├── how_to_use.md        # Operations Playbook
    ├── jd.md                # Job Description Context
    ├── prd.md               # Product Requirements Document
    ├── requirement.md       # Software Requirement Specifications (SRS)
    ├── task.md              # Milestones Tracking
    └── tech.md              # Detailed Technical Architecture Specifications
```

---

## ⚙️ Installation & Setup

### 1. Prerequisites

- Python 3.12+
- Optional: MongoDB, Redis, and Apache Spark (for SparkEngine)

### 2. Setup Environment

Create a virtual environment, activate it, and install dependencies:

```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (macOS/Linux)
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configurations

Copy the example environment template and configure settings:

```bash
cp .env.example .env
```

Edit the `.env` file with appropriate values:
```ini
# Execution Engine (local or spark)
ENGINE_TYPE=local

# MongoDB Configuration
MONGO_URI=mongodb://localhost:27017
MONGO_DB_NAME=wsdcs_dev

# Redis Configuration
REDIS_HOST=localhost
REDIS_PORT=6379

# Ingestion Settings
MIN_TOKEN_COUNT=100
BOILERPLATE_RATIO_THRESHOLD=0.15

# Hugging Face Publisher Settings
HF_TOKEN=your_hugging_face_token
HF_ORG_OR_USER=your_hf_username
```

---

## 🚀 Usage

WSDCS exposes a unified command-line interface via `run.py` to trigger individual stages or run end-to-end tasks.

### 1. Run Seeder Script (Local Verification)
To test the entire pipeline end-to-end with pre-configured mock data:
```bash
python seed_data.py
```
This script will:
- Write 10 high-quality seed HTML documents.
- Process the files through the Local Processing Engine (Boilerplate removal, MinHash Deduplication, and Scoring).
- Generate Train/Val/Test Arrow partitions.

### 2. Distributed Web Crawling
Crawl a specific set of seed URLs:
```bash
python run.py --stage crawl --urls "http://quotes.toscrape.com,https://news.ycombinator.com"
```

### 3. Run Deduplication & Quality Filtering Engine
Process raw crawled data using the selected processing engine (`local` or `spark` in `.env`):
```bash
python run.py --stage process
```

### 4. Publish Dataset Splits to Hugging Face
Partition unique, high-quality documents into Arrow datasets and publish them:
```bash
python run.py --stage publish --version v1.0.0
```

### 5. Run GDPR / Compliance Erasure
Check out the registered URL/Hash deletions list and execute a purge on the outputs directory:
```bash
python run.py --stage compliance --action run_cleanup
```

### 6. Start compliance FastAPI app
Start the background server tracking compliance requests:
```bash
python run.py --stage compliance --action start_api
```

### 7. Run Streamlit Control Center UI
Launch the management dashboard to coordinate runs, check statistics, and submit erasure forms:
```bash
streamlit run dashboard.py
```

---

## 🧪 Running Tests

Ensure all units behave properly by executing the `pytest` suite:

```bash
pytest
```

---

## ⚖️ GDPR Compliance REST API

When the API is running (`http://127.0.0.1:8000`), compliance officers can register right-to-erasure audits.

| Method | Endpoint | Description | Payload Schema |
|---|---|---|---|
| **GET** | `/` | Checks system API connection status | None |
| **POST** | `/compliance/erasure` | Submits URL or hash for complete dataset purge | `{"value": "string"}` |
| **GET** | `/compliance/blacklist` | Lists all blacklisted URL and hash values | None |
| **POST** | `/compliance/run_cleanup` | Manually triggers the GDPR cleanup worker thread | None |

---

## 🛡️ License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
