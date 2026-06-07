from typing import List, Tuple, Set, Dict, Any, Optional
from datasketch import MinHash, MinHashLSH
import re

class LSHDeduplicator:
    def __init__(self, threshold: float = 0.80, num_perm: int = 128):
        self.threshold = threshold
        self.num_perm = num_perm
        self.lsh = MinHashLSH(threshold=threshold, num_perm=num_perm)
        # Store computed MinHashes to prevent re-shingling
        self.hashes = {}

    def get_shingles(self, text: str, k: int = 5) -> Set[str]:
        """Splits the text into overlapping k-character substrings (shingles)."""
        # Normalize text: lowercase and remove extra whitespaces
        normalized = re.sub(r'\s+', ' ', text.lower().strip())
        if len(normalized) < k:
            return {normalized} if normalized else set()
        return {normalized[i:i+k] for i in range(len(normalized) - k + 1)}

    def compute_minhash(self, text: str) -> MinHash:
        """Computes a 128-hash MinHash signature for a text block."""
        shingles = self.get_shingles(text)
        m = MinHash(num_perm=self.num_perm)
        for shingle in shingles:
            m.update(shingle.encode('utf-8'))
        return m

    def deduplicate_batch(self, documents: List[Dict[str, Any]], domain_trust_scores: Dict[str, float]) -> List[Dict[str, Any]]:
        """
        Executes exact & MinHash LSH deduplication on a batch of document dicts.
        Sorts the batch by domain_trust_score (descending) first, so that
        the canonical copy is always elected from the most trusted domain.
        
        Returns the list of documents with updated `dedupe_status` and `duplicate_of`.
        """
        # Sort documents by domain trust score descending, and then crawl_timestamp ascending
        def get_sort_key(d):
            url = d.get("url", "")
            from urllib.parse import urlparse
            domain = urlparse(url).netloc
            trust = domain_trust_scores.get(domain, 0.5)
            # Higher trust score first; then older crawl times first
            return (-trust, d.get("crawl_timestamp", 0))

        sorted_docs = sorted(documents, key=get_sort_key)
        
        exact_seen = {}  # content_hash -> url
        results = []

        for doc in sorted_docs:
            url = doc["url"]
            content_hash = doc["content_hash"]
            text = doc["text"]
            
            # 1. Exact Hash Deduplication
            if content_hash in exact_seen:
                doc["dedupe_status"] = "exact_duplicate"
                doc["duplicate_of"] = exact_seen[content_hash]
                results.append(doc)
                continue
                
            exact_seen[content_hash] = url

            # 2. Near-Duplicate LSH Check
            m = self.compute_minhash(text)
            
            # Query LSH for matching candidate URLs
            candidates = self.lsh.query(m)
            
            if candidates:
                # Candidate found. Mark as near_duplicate of the first candidate
                doc["dedupe_status"] = "near_duplicate"
                doc["duplicate_of"] = candidates[0]
            else:
                # No matches. Mark as canonical and insert to LSH index
                doc["dedupe_status"] = "canonical"
                doc["duplicate_of"] = None
                self.lsh.insert(url, m)
                
            results.append(doc)

        return results
