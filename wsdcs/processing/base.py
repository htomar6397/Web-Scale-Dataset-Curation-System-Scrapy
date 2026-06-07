from typing import Dict, Any, List
import time

class ProcessingEngine:
    def __init__(self, run_id: str):
        self.run_id = run_id

    def load_extracted_documents(self) -> List[Dict[str, Any]]:
        """Loads all parsed documents with 'pending' status from the raw storage."""
        raise NotImplementedError

    def run_deduplication(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Performs exact and near-duplicate MinHash LSH checks."""
        raise NotImplementedError

    def run_scoring(self, docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Computes composite quality scores and PII blocking."""
        raise NotImplementedError

    def save_processed_results(self, docs: List[Dict[str, Any]]):
        """Saves deduplicated and scored outputs to the gold directory."""
        raise NotImplementedError

    def execute_pipeline(self) -> Dict[str, Any]:
        """Runs the entire pipeline sequentially: Load -> Dedup -> Score -> Save."""
        start_time = time.time()
        print(f"[{self.__class__.__name__}] Starting pipeline run: {self.run_id}")
        
        docs = self.load_extracted_documents()
        input_count = len(docs)
        print(f"Loaded {input_count} documents for processing.")

        if input_count == 0:
            return {
                "run_id": self.run_id,
                "status": "completed",
                "input_count": 0,
                "output_count": 0,
                "duration": time.time() - start_time
            }

        # Step 1: Deduplication
        print("Executing exact and near-duplicate checks...")
        dedupped_docs = self.run_deduplication(docs)
        
        # Step 2: Scoring
        print("Executing quality scoring and PII verification...")
        scored_docs = self.run_scoring(dedupped_docs)

        # Step 3: Persistence
        print("Persisting processed outputs to storage...")
        self.save_processed_results(scored_docs)

        output_count = sum(1 for d in scored_docs if d.get("dedupe_status") == "canonical" and not d.get("is_pii_blocked", False))
        
        duration = time.time() - start_time
        print(f"[{self.__class__.__name__}] Pipeline execution completed in {duration:.2f}s. Canonical outputs: {output_count}/{input_count}")
        
        return {
            "run_id": self.run_id,
            "status": "completed",
            "input_count": input_count,
            "output_count": output_count,
            "duration": duration
        }
