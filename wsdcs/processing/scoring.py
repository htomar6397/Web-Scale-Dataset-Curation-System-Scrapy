import re
import math
from typing import Dict, Any, Tuple, List

# A simple fallback word bigram language model for perplexity scoring
# pre-trained on a tiny representative English corpus structure.
class SimplePerplexityModel:
    def __init__(self):
        # Top 100 common English words to estimate a baseline unigram frequency
        # and fallback probabilities.
        self.common_unigrams = {
            "the": 0.06, "of": 0.03, "and": 0.03, "to": 0.02, "a": 0.02,
            "in": 0.02, "is": 0.01, "it": 0.01, "you": 0.01, "that": 0.01,
            "he": 0.01, "was": 0.01, "for": 0.01, "on": 0.01, "are": 0.01,
            "as": 0.01, "with": 0.01, "his": 0.01, "they": 0.01, "i": 0.01,
            "at": 0.01, "be": 0.01, "this": 0.01, "have": 0.01, "from": 0.01
        }
        self.default_prob = 1e-5

    def calculate_perplexity(self, text: str) -> float:
        """
        Estimates text perplexity based on a simple unigram log-likelihood.
        Repetitive, scrambled, or non-English prose yields higher perplexity.
        """
        words = [w.lower().strip(",.!?\"()'-") for w in text.split()]
        words = [w for w in words if w]
        if not words:
            return 999.0
        
        log_prob_sum = 0.0
        for w in words:
            prob = self.common_unigrams.get(w, self.default_prob)
            log_prob_sum += math.log(prob)
            
        avg_log_prob = log_prob_sum / len(words)
        perplexity = math.exp(-avg_log_prob)
        return min(perplexity, 5000.0)

    def get_score(self, text: str, max_allowed: float = 3000.0) -> float:
        """Returns perplexity score Q_perplexity in [0, 1]."""
        perp = self.calculate_perplexity(text)
        # Higher score = lower perplexity (better text fluency)
        return max(0.0, 1.0 - (perp / max_allowed))


class QualityScorer:
    def __init__(self):
        self.perp_model = SimplePerplexityModel()
        # Regex patterns for PII checks
        self.pii_patterns = {
            "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            "phone": re.compile(r'\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'),
            "ssn": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
            "credit_card": re.compile(r'\b(?:\d{4}[-\s]?){3}\d{4}\b')
        }

    def lexical_diversity(self, text: str, window_size: int = 500) -> float:
        """Calculates sliding Type-Token Ratio (TTR) over a window size."""
        words = text.split()
        if not words:
            return 0.0
        
        if len(words) <= window_size:
            return len(set(words)) / len(words)
            
        ttr_scores = []
        for i in range(len(words) - window_size + 1):
            window = words[i:i+window_size]
            ttr_scores.append(len(set(window)) / window_size)
            
        return sum(ttr_scores) / len(ttr_scores)

    def structural_integrity(self, text: str) -> float:
        """
        Penalizes code blocks, navigation menus, or list-only layouts.
        Evaluates paragraph density and sentence terminal punctuation.
        """
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        if not paragraphs:
            return 0.0

        # Density of sentence terminators (., !, ?) in the text
        words = text.split()
        if not words:
            return 0.0
            
        terminators = sum(1 for w in words if w.endswith(('.', '!', '?')))
        terminator_density = terminators / len(words)

        # Penalize text with too few terminators (e.g. lists, keyword stuffing)
        # or too many terminators (e.g. short logs, tables)
        if 0.02 <= terminator_density <= 0.12:
            structure_score = 1.0
        else:
            # Linear decay
            distance = min(abs(terminator_density - 0.07), 0.3)
            structure_score = max(0.0, 1.0 - (distance * 3))

        return structure_score

    def check_pii_density(self, text: str) -> Tuple[bool, float]:
        """
        Evaluates PII match counts.
        Returns (is_blocked, pii_ratio). Blocked if PII tokens > 2% of total tokens.
        """
        words = text.split()
        total_tokens = len(words)
        if total_tokens == 0:
            return False, 0.0

        pii_tokens_count = 0
        for pii_type, pattern in self.pii_patterns.items():
            matches = pattern.findall(text)
            pii_tokens_count += len(matches)

        pii_ratio = pii_tokens_count / total_tokens
        is_blocked = pii_ratio > 0.02
        return is_blocked, pii_ratio

    def compute_composite_score(self, doc_dict: Dict[str, Any], trust_score: float = 0.5) -> Tuple[float, Dict[str, float], bool]:
        """
        Computes composite Q quality score in [0, 1].
        Q = 0.25 * Perp + 0.20 * Div + 0.20 * Struct + 0.15 * Trust + 0.10 * Safety + 0.10 * Freshness
        """
        text = doc_dict.get("text", "")
        
        # 1. Perplexity score
        s_perplexity = self.perp_model.get_score(text)

        # 2. Lexical diversity
        s_diversity = self.lexical_diversity(text)

        # 3. Structural integrity
        s_structure = self.structural_integrity(text)

        # 4. Domain Trust (passed in)
        s_trust = trust_score

        # 5. Safety & PII filter
        is_pii_blocked, pii_ratio = self.check_pii_density(text)
        s_safety = 0.0 if is_pii_blocked else (1.0 - min(pii_ratio * 50, 1.0))

        # 6. Freshness Bonus (crawl timestamp vs modification/publication date)
        # For demo, defaults to 1.0. Decays if pub_date is old.
        s_freshness = 1.0
        
        composite_score = (
            0.25 * s_perplexity +
            0.20 * s_diversity +
            0.20 * s_structure +
            0.15 * s_trust +
            0.10 * s_safety +
            0.10 * s_freshness
        )
        
        breakdown = {
            "perplexity": s_perplexity,
            "diversity": s_diversity,
            "structure": s_structure,
            "trust": s_trust,
            "safety": s_safety,
            "freshness": s_freshness
        }

        return round(composite_score, 4), breakdown, is_pii_blocked
