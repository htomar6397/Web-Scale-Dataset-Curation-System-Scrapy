from dataclasses import dataclass, asdict, field
from typing import Dict, Any, List, Optional
import time

@dataclass
class DocumentMetadata:
    url: str
    content_hash: str  # SHA-256
    text: str
    title: Optional[str] = None
    author: Optional[str] = None
    publication_date: Optional[str] = None
    canonical_url: Optional[str] = None
    language: str = "unknown"
    language_confidence: float = 0.0
    quality_score: float = 0.0
    scores_breakdown: Dict[str, float] = field(default_factory=dict)
    crawl_timestamp: float = field(default_factory=time.time)
    raw_storage_path: Optional[str] = None
    cleaned_storage_path: Optional[str] = None
    dedupe_status: str = "pending"  # pending, exact_duplicate, near_duplicate, canonical
    duplicate_of: Optional[str] = None  # URL/Hash of canonical document
    dataset_version: Optional[str] = None
    metadata_microdata: Dict[str, Any] = field(default_factory=dict)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    is_pii_blocked: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'DocumentMetadata':
        # Safely handle keys that might be missing or extra
        filtered_data = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**filtered_data)

@dataclass
class PipelineRun:
    run_id: str
    stage: str  # crawl, extract, process, publish
    start_time: float = field(default_factory=time.time)
    end_time: Optional[float] = None
    input_count: int = 0
    output_count: int = 0
    status: str = "running"  # running, completed, failed
    error_message: Optional[str] = None
    parameters: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class DomainPolicy:
    domain: str
    trust_score: float = 0.5
    crawl_delay: float = 1.0
    last_crawled: float = 0.0
    robots_txt_rules: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
