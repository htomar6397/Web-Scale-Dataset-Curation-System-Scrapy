import streamlit as st
import pandas as pd
import time
import requests
from pathlib import Path
from wsdcs.config import Config
from wsdcs.storage.mongo_client import get_db
from wsdcs.storage.models import PipelineRun
from wsdcs.processing.local_engine import LocalProcessingEngine
from wsdcs.publication.hf_publisher import DatasetPublisher
from wsdcs.compliance.erasure import GDPRCleanupJob
from typing import cast

# Set page config
st.set_page_config(
    page_title="WSDCS Control Center",
    page_icon="🕸️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom premium styling
st.markdown("""
<style>
    /* Dark glassmorphic styling */
    .stApp {
        background-color: #0d1117 !important;
        color: #c9d1d9 !important;
    }
    .stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6, .stApp p, .stApp span, .stApp label {
        color: #c9d1d9 !important;
    }
    .metric-card {
        background: rgba(22, 27, 34, 0.8) !important;
        border: 1px solid rgba(48, 54, 61, 0.8) !important;
        border-radius: 12px;
        padding: 20px;
        text-align: center;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        transition: transform 0.2s;
    }
    .metric-card:hover {
        transform: translateY(-5px);
        border-color: #58a6ff !important;
    }
    .metric-value {
        font-size: 2.2rem;
        font-weight: bold;
        color: #58a6ff !important;
        margin-bottom: 5px;
    }
    .metric-label {
        font-size: 0.9rem;
        color: #8b949e !important;
        text-transform: uppercase;
        letter-spacing: 1px;
    }
    .header-gradient {
        background: linear-gradient(90deg, #58a6ff 0%, #bc8cff 100%) !important;
        -webkit-background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
        display: block !important;
        font-weight: 800;
        font-size: 2.5rem;
        margin-bottom: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# App Title
st.markdown('<h1 class="header-gradient">Web-Scale Dataset Curation (WSDCS) Dashboard</h1>', unsafe_allow_html=True)
st.markdown("---")

# Database instance
db = get_db()

# Sidebar options
st.sidebar.title("Configuration & Scope")
st.sidebar.info(f"⚡ **Active Engine:** `{Config.ENGINE_TYPE.upper()}`")
st.sidebar.markdown(f"📂 **Raw Folder:** `{Config.RAW_DIR.name}`")
st.sidebar.markdown(f"🏆 **Gold Folder:** `{Config.GOLD_DIR.name}`")

# Compliance API Connection Check
COMPLIANCE_API_URL = "http://127.0.0.1:8000"
try:
    status_res = requests.get(COMPLIANCE_API_URL, timeout=1)
    if status_res.status_code == 200:
        api_status_html = '<span style="color:#57f4a6; font-weight:bold;">🟢 ONLINE</span>'
    else:
        api_status_html = '<span style="color:#ff6b6b; font-weight:bold;">🔴 OFFLINE</span>'
except Exception:
    api_status_html = '<span style="color:#ff6b6b; font-weight:bold;">🔴 OFFLINE</span>'

st.sidebar.markdown(f"🔗 **Compliance API:** {api_status_html}", unsafe_allow_html=True)

# 1. Statistics Cards
st.subheader("📊 Corpus Statistics")
docs = db.list_documents(limit=5000)
df_docs: pd.DataFrame = pd.DataFrame(docs)

col1, col2, col3, col4, col5 = st.columns(5)

if len(df_docs) > 0:
    total_crawled = len(df_docs)
    canonical_count = len(df_docs[df_docs["dedupe_status"] == "canonical"])
    exact_dup_count = len(df_docs[df_docs["dedupe_status"] == "exact_duplicate"])
    near_dup_count = len(df_docs[df_docs["dedupe_status"] == "near_duplicate"])
    pii_blocked_count = len(df_docs[df_docs["is_pii_blocked"] == True])
else:
    total_crawled = 0
    canonical_count = 0
    exact_dup_count = 0
    near_dup_count = 0
    pii_blocked_count = 0

# Fetch active blacklist from the compliance API
try:
    response = requests.get(f"{COMPLIANCE_API_URL}/compliance/blacklist", timeout=2)
    if response.status_code == 200:
        blacklist = response.json()
    else:
        blacklist = db.get_erasure_blacklist()
except Exception:
    blacklist = db.get_erasure_blacklist()

blacklist_count = len(blacklist)

with col1:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{total_crawled}</div><div class="metric-label">Total Crawled</div></div>', unsafe_allow_html=True)
with col2:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{canonical_count}</div><div class="metric-label">Canonical (Unique)</div></div>', unsafe_allow_html=True)
with col3:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{near_dup_count + exact_dup_count}</div><div class="metric-label">Duplicates Dropped</div></div>', unsafe_allow_html=True)
with col4:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{pii_blocked_count}</div><div class="metric-label">PII Blocked</div></div>', unsafe_allow_html=True)
with col5:
    st.markdown(f'<div class="metric-card"><div class="metric-value">{blacklist_count}</div><div class="metric-label">Compliance Erasures</div></div>', unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# Tabs
tab1, tab2, tab3 = st.tabs(["🚀 Pipeline Operations", "🔍 Corpus Explorer", "⚖️ Compliance & Erasure"])

# Tab 1: Pipeline Operations
with tab1:
    st.subheader("Execute Pipeline Stages")
    st.write("Trigger each step of the pipeline or run the entire processing flow.")

    col_btn1, col_btn2, col_btn3 = st.columns(3)

    with col_btn1:
        st.markdown("### Step 1: Crawl & Extract")
        st.write("Crawls start URLs recursively and writes raw JSON records.")
        start_urls_input = st.text_area("Start URLs (comma separated)", "http://quotes.toscrape.com")
        if st.button("Run Crawler", type="primary", use_container_width=True):
            with st.spinner("Executing spider..."):
                # Run Scrapy spider via run script
                from scrapy.crawler import CrawlerProcess
                from scrapy.utils.project import get_project_settings
                import os
                import subprocess

                # We run it via a command line script to prevent reactor thread crashes in streamlit
                script_path = Config.BASE_DIR / "run.py"
                cmd = ["python", str(script_path), "--stage", "crawl", "--urls", start_urls_input]
                res = subprocess.run(cmd, capture_output=True, text=True)
                st.code(res.stdout)
                st.success("Crawling Stage Complete!")
                st.rerun()

    with col_btn2:
        st.markdown("### Step 2: Deduplicate & Score")
        st.write("Applies exact + MinHash LSH and computes composite quality score.")
        
        if st.button("Run Processing Engine", type="primary", use_container_width=True):
            with st.spinner("Running Processing transformations..."):
                run_id = f"v_{int(time.time())}"
                # Save run to DB
                db.register_pipeline_run(PipelineRun(run_id=run_id, stage="process"))
                
                engine = LocalProcessingEngine(run_id)
                res = engine.execute_pipeline()
                
                db.update_pipeline_run(run_id, status="completed", output_count=res["output_count"])
                st.json(res)
                st.success("Processing Engine Finished!")
                st.rerun()

    with col_btn3:
        st.markdown("### Step 3: Publish Splits")
        st.write("Splits canonical docs into Train/Val/Test and generates dataset cards.")
        
        version_input = st.text_input("Dataset Version Tag", "v1.0.0")
        if st.button("Run Publication", type="primary", use_container_width=True):
            with st.spinner("Compiling Arrow splits..."):
                publisher = DatasetPublisher(version_input)
                try:
                    path, sizes = publisher.publish()
                    st.success(f"Published splits successfully at `{path}`!")
                    st.write("Split Counts:")
                    st.json(sizes)
                except Exception as e:
                    st.error(f"Publication failed: {e}")

# Tab 2: Corpus Explorer
with tab2:
    st.subheader("Explore Collected Metadata")
    
    if len(df_docs) > 0:
        search_q = st.text_input("🔍 Search documents by URL or Content Hash")
        
        filtered_df: pd.DataFrame = df_docs
        if search_q:
            filtered_df = cast(
                pd.DataFrame,
                df_docs.loc[
                    df_docs["url"].str.contains(search_q, case=False, na=False) |
                    df_docs["content_hash"].str.contains(search_q, case=False, na=False)
                ]
            )

        # Display dataframe columns
        cols_to_show = ["url", "language", "language_confidence", "quality_score", "dedupe_status", "is_pii_blocked"]
        st.dataframe(filtered_df[cols_to_show].head(50), use_container_width=True)

        # Expand specific doc details
        st.markdown("### Document Details Viewer")
        selected_url = st.selectbox("Select document URL to view detailed JSON", filtered_df["url"].tolist())
        if selected_url:
            doc_detail = db.find_document_by_url(selected_url)
            if doc_detail:
                st.json(doc_detail)
    else:
        st.info("No documents found in the database. Run the crawler first!")

# Tab 3: Compliance & Erasure
with tab3:
    st.subheader("⚖️ Right-to-Erasure Requests (GDPR / CCPA)")
    st.write("Submit URLs or content hashes to remove them entirely from output Parquet datasets.")

    erasure_input = st.text_input("Submit URL or SHA-256 Content Hash for complete purge")
    
    col_e1, col_e2 = st.columns(2)
    with col_e1:
        if st.button("Submit Erasure Request", type="primary", use_container_width=True):
            if erasure_input:
                try:
                    payload = {"value": erasure_input}
                    res = requests.post(f"{COMPLIANCE_API_URL}/compliance/erasure", json=payload, timeout=5)
                    if res.status_code == 200:
                        data = res.json()
                        st.success(f"Backend Request Success: {data.get('message', '')}")
                    else:
                        st.error(f"Backend error ({res.status_code}): {res.text}")
                except Exception as e:
                    # Fallback to direct DB write if API is down
                    success = db.add_to_erasure_blacklist(erasure_input)
                    if success:
                        st.success(f"Added to erasure blacklist via direct DB: `{erasure_input}`")
                        # Run cleanup
                        job = GDPRCleanupJob()
                        res_purge = job.run_purge()
                        st.write(res_purge)
                        st.success("GDPR Clean up job run complete!")
                    else:
                        st.error(f"Failed to add to blacklist: {e}")
                st.rerun()
            else:
                st.warning("Please specify a URL or hash.")
                
    with col_e2:
        if st.button("Trigger Immediate Clean up Job", use_container_width=True):
            try:
                res = requests.post(f"{COMPLIANCE_API_URL}/compliance/run_cleanup", timeout=60)
                if res.status_code == 200:
                    data = res.json()
                    st.write(data.get("result", {}))
                    st.success(data.get("message", "Immediate purge complete!"))
                else:
                    st.error(f"Backend error ({res.status_code}): {res.text}")
            except Exception as e:
                # Fallback to direct execution if API is down
                job = GDPRCleanupJob()
                res_purge = job.run_purge()
                st.write(res_purge)
                st.success(f"Completed GDPR Purge execution directly (API down): {e}")
            st.rerun()

    st.markdown("### Current Active Erasure Blacklist")
    st.write(blacklist)
