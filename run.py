import argparse
import sys
import os
import subprocess
import time
from wsdcs.config import Config
from wsdcs.storage.mongo_client import get_db
from wsdcs.storage.models import PipelineRun
from wsdcs.processing.local_engine import LocalProcessingEngine
from wsdcs.processing.spark_engine import SparkProcessingEngine
from wsdcs.publication.hf_publisher import DatasetPublisher
from wsdcs.compliance.erasure import GDPRCleanupJob

def find_venv_bin(bin_name: str) -> str:
    """Finds the path to a binary inside the virtual environment."""
    paths_to_check = [
        Config.BASE_DIR / ".venv" / "Scripts" / f"{bin_name}.exe",
        Config.BASE_DIR / ".venv" / "bin" / f"{bin_name}.exe",
        Config.BASE_DIR / ".venv" / "bin" / bin_name,
    ]
    for path in paths_to_check:
        if path.exists():
            return str(path)
    return bin_name

def run_crawling(start_urls: str):
    print(f"[*] Starting Crawling stage. Target URLs: {start_urls}")
    # Run Scrapy spider as a subprocess to keep reactor loop clean
    cmd = [
        "scrapy", "crawl", "wsdcs_spider",
        "-a", f"start_urls={start_urls}"
    ]
    try:
        cmd[0] = find_venv_bin("scrapy")
        print(f"Executing: {' '.join(cmd)}")
        subprocess.run(cmd, check=True, cwd=str(Config.BASE_DIR))
        print("[+] Crawling stage finished successfully.")
    except Exception as e:
        print(f"[-] Crawling stage failed: {e}")
        sys.exit(1)

def run_processing(run_id: str):
    print(f"[*] Starting Processing stage (Engine: {Config.ENGINE_TYPE}, Run ID: {run_id}).")
    db = get_db()
    
    # Register run
    db.register_pipeline_run(PipelineRun(run_id=run_id, stage="process"))
    
    try:
        if Config.ENGINE_TYPE == "spark":
            engine = SparkProcessingEngine(run_id)
        else:
            engine = LocalProcessingEngine(run_id)
            
        res = engine.execute_pipeline()
        
        db.update_pipeline_run(run_id, status="completed", output_count=res["output_count"])
        print(f"[+] Processing complete: {res}")
    except Exception as e:
        db.update_pipeline_run(run_id, status="failed", output_count=0, error_message=str(e))
        print(f"[-] Processing stage failed: {e}")
        sys.exit(1)

def run_publication(version: str):
    print(f"[*] Starting Publication stage. Release: {version}")
    try:
        publisher = DatasetPublisher(version)
        path, sizes = publisher.publish()
        print(f"[+] Publication complete. Location: {path}")
        print(f"[+] Splits statistics: {sizes}")
    except Exception as e:
        print(f"[-] Publication stage failed: {e}")
        sys.exit(1)

def run_compliance_cleanup():
    print("[*] Starting Compliance Cleanup Job...")
    try:
        job = GDPRCleanupJob()
        res = job.run_purge()
        print(f"[+] Compliance cleanup complete: {res}")
    except Exception as e:
        print(f"[-] Compliance cleanup failed: {e}")
        sys.exit(1)

def start_compliance_api():
    print("[*] Starting Compliance FastAPI Server...")
    # Find uvicorn binary
    cmd = ["uvicorn", "wsdcs.compliance.app:app", "--host", "127.0.0.1", "--port", "8000", "--reload"]
    cmd[0] = find_venv_bin("uvicorn")
            
    try:
        print(f"Executing: {' '.join(cmd)}")
        subprocess.run(cmd, cwd=str(Config.BASE_DIR))
    except KeyboardInterrupt:
        print("\nCompliance API stopped.")

def main():
    parser = argparse.ArgumentParser(description="WSDCS Unified CLI Runner")
    parser.add_argument(
        "--stage", 
        choices=["crawl", "process", "publish", "compliance", "all"], 
        required=True,
        help="Pipeline stage to execute."
    )
    parser.add_argument(
        "--urls", 
        default="http://quotes.toscrape.com", 
        help="Comma-separated start URLs for Scrapy crawl stage."
    )
    parser.add_argument(
        "--version", 
        default="v1.0.0", 
        help="Dataset version tag for publish stage."
    )
    parser.add_argument(
        "--action", 
        choices=["run_cleanup", "start_api"], 
        default="run_cleanup",
        help="Action for compliance stage."
    )
    
    args = parser.parse_args()
    
    Config.print_summary()
    
    run_id = f"run_{int(time.time())}"

    if args.stage == "crawl":
        run_crawling(args.urls)
    elif args.stage == "process":
        run_processing(run_id)
    elif args.stage == "publish":
        run_publication(args.version)
    elif args.stage == "compliance":
        if args.action == "run_cleanup":
            run_compliance_cleanup()
        elif args.action == "start_api":
            start_compliance_api()
    elif args.stage == "all":
        print("=== Running Complete End-to-End Pipeline ===")
        run_crawling(args.urls)
        run_processing(run_id)
        run_publication(args.version)
        print("=== End-to-End Pipeline Finished successfully ===")

if __name__ == "__main__":
    main()
