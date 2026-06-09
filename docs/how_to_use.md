# How to Use WSDCS (Web-Scale Dataset Curation System)

Welcome to the **Web-Scale Dataset Curation System (WSDCS)**! This document provides detailed, step-by-step instructions on setting up your environment, running the curation pipeline via the unified CLI, using the interactive Streamlit Control Center, testing compliance API endpoints, and running the unit/integration tests.

---

## 1. Setup & Environment Configuration

Before running the application, ensure you have Python 3.12+ installed.

### 1.1 Virtual Environment Setup
Create and activate a Python virtual environment:
```powershell
# Create environment
python -m venv .venv

# Activate environment (Windows)
.venv\Scripts\Activate.ps1
```

### 1.2 Dependencies Installation
Install project dependencies from `requirements.txt`:
```powershell
pip install -r requirements.txt
```

### 1.3 Configuration (`.env`)
Create a `.env` configuration file in the project root [project 1](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201) (you can copy [.env.example](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/.env.example)):
```ini
# Core Configuration
ENGINE_TYPE=local # Options: local, spark

# Paths
DATA_DIR=data
RAW_DIR=data/raw
GOLD_DIR=data/gold

# Extraction Thresholds
BOILERPLATE_RATIO_THRESHOLD=0.15
MIN_TOKEN_COUNT=100
LANG_CONFIDENCE_THRESHOLD=0.85

# Storage Credentials
MONGO_URI=mongodb://localhost:27017/wsdcs
```

---

## 2. Running via Unified CLI

WSDCS features a unified CLI entry point [run.py](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/run.py) to execute stages of the curation flow.

### 2.1 Complete End-to-End Pipeline
Runs crawling, processing, and publishing sequentially:
```powershell
python run.py --stage all --urls "http://quotes.toscrape.com,https://books.toscrape.com"
```

### 2.2 Execution of Individual Stages

*   **Acquisition / Crawling:**
    ```powershell
    python run.py --stage crawl --urls "http://quotes.toscrape.com"
    ```
*   **Processing (Deduplication, Quality Gate, Scoring):**
    ```powershell
    python run.py --stage process
    ```
*   **Publication (Dataset Splits & Cards generation):**
    ```powershell
    python run.py --stage publish --version v1.0.0
    ```

---

## 3. Running the Streamlit Web Control Center

The visual dashboard [dashboard.py](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/dashboard.py) allows you to execute operations, query corpus metadata, view quality metrics, and manage right-to-erasure compliance.

### 3.1 Launching the Dashboard
Execute the following command to start Streamlit:
```powershell
streamlit run dashboard.py --server.port 8501
```

Once running, navigate to `http://localhost:8501` to access:
*   **Pipeline Operations Tab:** Start crawling, processing, and publishing directly from the web interface.
*   **Corpus Explorer Tab:** Filter and search documents by URL or hash value, and view full JSON documents.
*   **Compliance & Erasure Tab:** Add URL blacklist requests and trigger GDPR erasure cleanup jobs.

---

## 4. Right-to-Erasure API & Compliance Job

To comply with data privacy policies (GDPR/CCPA), WSDCS provides a service to purge blacklisted URLs.

### 4.1 Running the Compliance API
Start the FastAPI server:
```powershell
python run.py --stage compliance --action start_api
```
This runs the server at `http://127.0.0.1:8000`.

### 4.2 Submit a Blacklist Request
To request document removal, send a JSON request:
```bash
curl -X POST "http://127.0.0.1:8000/compliance/erasure" \
     -H "Content-Type: application/json" \
     -d '{"value": "http://quotes.toscrape.com/page/2/"}'
```

### 4.3 Trigger the Purge Process
To execute cleanup and remove matching documents from database and parquet files:
```powershell
python run.py --stage compliance --action run_cleanup
```

---

## 5. Automated Verification Suite

Run all unit and integration tests using `pytest`:
```powershell
python -m pytest tests/
```

---

## 6. Project References
For background documentation, refer to:
*   [Product Requirements Document (PRD.md)](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/docs/prd.md)
*   [Technical Architecture & Specs (tech.md)](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/docs/tech.md)
*   [Software Requirements Specifications (requirement.md)](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/docs/requirement.md)
*   [Job Description Context (jd.md)](file:///c:/Users/newuser/Desktop/aaa/socketAI/project%201/docs/jd.md)
