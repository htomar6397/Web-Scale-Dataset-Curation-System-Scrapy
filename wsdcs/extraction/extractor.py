import re
import hashlib
from typing import Dict, Any, Tuple, Optional
from bs4 import BeautifulSoup
from charset_normalizer import detect
from langdetect import detect_langs
from wsdcs.config import Config
from wsdcs.storage.mongo_client import get_db
from wsdcs.storage.models import DocumentMetadata
from wsdcs.extraction.table import parse_tables

class HTMLDocumentExtractor:
    def __init__(self):
        self.db = get_db()
        # Tags/Selectors to remove during cleanup
        self.cleanup_selectors = [
            "script", "style", "noscript", "iframe", "header", "footer", 
            "nav", "sidebar", "aside", ".ads", ".ad", "#sidebar", ".comment", 
            ".comments", ".menu", ".navbar", ".navigation", "#header", "#footer"
        ]

    def extract_and_validate(self, raw_html: str, url: str, crawl_timestamp: float) -> Tuple[Optional[DocumentMetadata], Optional[str]]:
        """
        Parses raw HTML, runs quality checks, extracts text, metadata, tables,
        and returns a validated DocumentMetadata object. If validation fails, returns (None, reject_reason).
        """
        # 1. Encoding detection and normalization
        try:
            detected = detect(raw_html.encode('utf-8', errors='ignore'))
            encoding = detected.get("encoding") or "utf-8"
        except Exception:
            encoding = "utf-8"

        # 2. BeautifulSoup DOM parsing
        try:
            soup = BeautifulSoup(raw_html, "lxml")
        except Exception:
            # Fallback to standard html.parser
            soup = BeautifulSoup(raw_html, "html.parser")

        if not soup or not soup.find("body"):
            return None, "empty_body_or_invalid_html"

        # Extract table data before stripping the tags
        tables = parse_tables(soup)

        # 3. Metadata extraction
        title = self._extract_title(soup)
        canonical_url = self._extract_canonical_url(soup) or url
        author = self._extract_author(soup)
        pub_date = self._extract_pub_date(soup)
        og_metadata = self._extract_og_metadata(soup)

        # 4. Content cleaning & text extraction
        cleaned_soup = BeautifulSoup(str(soup), "lxml")  # Clone to avoid mutating original for tables
        for selector in self.cleanup_selectors:
            for element in cleaned_soup.select(selector):
                element.decompose()

        # Extract text from remaining DOM
        paragraphs = []
        for p in cleaned_soup.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li"]):
            text = p.get_text().strip()
            # Basic text filters
            if text and len(text.split()) > 3:  # Skip very short line fragments
                paragraphs.append(text)

        cleaned_text = "\n\n".join(paragraphs)

        # 5. Exact content hash calculation
        content_hash = hashlib.sha256(cleaned_text.encode('utf-8')).hexdigest()

        # 6. Quality Gate: Boilerplate Ratio Check
        raw_size = len(raw_html.encode('utf-8'))
        cleaned_size = len(cleaned_text.encode('utf-8'))
        boilerplate_ratio = (cleaned_size / raw_size) if raw_size > 0 else 0.0
        if boilerplate_ratio < Config.BOILERPLATE_RATIO_THRESHOLD:
            return None, f"boilerplate_gate_failed (ratio: {boilerplate_ratio:.4f} < {Config.BOILERPLATE_RATIO_THRESHOLD * 100}%)"

        # 7. Quality Gate: Token Count Check
        tokens = cleaned_text.split()
        token_count = len(tokens)
        if token_count < Config.MIN_TOKEN_COUNT:
            return None, f"token_count_gate_failed (count: {token_count} < {Config.MIN_TOKEN_COUNT})"

        # 8. Language Identification & Quality Gate
        try:
            lang_predictions = detect_langs(cleaned_text)
            primary_lang = lang_predictions[0]
            language = primary_lang.lang
            language_confidence = primary_lang.prob
        except Exception:
            language = "unknown"
            language_confidence = 0.0

        if language_confidence < Config.LANG_CONFIDENCE_THRESHOLD:
            return None, f"language_confidence_gate_failed (confidence: {language_confidence:.4f} < {Config.LANG_CONFIDENCE_THRESHOLD})"

        # All Gates Passed! Build metadata object
        metadata = DocumentMetadata(
            url=url,
            content_hash=content_hash,
            text=cleaned_text,
            title=title,
            author=author,
            publication_date=pub_date,
            canonical_url=canonical_url,
            language=language,
            language_confidence=language_confidence,
            crawl_timestamp=crawl_timestamp,
            metadata_microdata=og_metadata,
            tables=tables,
            dedupe_status="pending"
        )
        return metadata, None

    def _extract_title(self, soup: BeautifulSoup) -> Optional[str]:
        # Try title tag, then h1, then meta title
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        h1 = soup.find("h1")
        if h1:
            return h1.get_text().strip()
        meta_title = soup.find("meta", property="og:title")
        if meta_title and meta_title.get("content"):
            return meta_title["content"].strip()
        return None

    def _extract_canonical_url(self, soup: BeautifulSoup) -> Optional[str]:
        link_canonical = soup.find("link", rel="canonical")
        if link_canonical and link_canonical.get("href"):
            return link_canonical["href"].strip()
        meta_url = soup.find("meta", property="og:url")
        if meta_url and meta_url.get("content"):
            return meta_url["content"].strip()
        return None

    def _extract_author(self, soup: BeautifulSoup) -> Optional[str]:
        # Common author fields in meta tags
        for name in ["author", "creator", "twitter:creator"]:
            meta = soup.find("meta", attrs={"name": name})
            if meta and meta.get("content"):
                return meta["content"].strip()
        
        # Check property tags
        meta_prop = soup.find("meta", property="article:author")
        if meta_prop and meta_prop.get("content"):
            return meta_prop["content"].strip()
            
        # Look for schema author spans
        author_el = soup.find(class_=re.compile("author|byline", re.IGNORECASE))
        if author_el:
            return author_el.get_text().strip()
        return None

    def _extract_pub_date(self, soup: BeautifulSoup) -> Optional[str]:
        for name in ["date", "pubdate", "publish-date", "publication_date", "article:published_time"]:
            meta = soup.find("meta", attrs={"name": name}) or soup.find("meta", property=name)
            if meta and meta.get("content"):
                return meta["content"].strip()
        return None

    def _extract_og_metadata(self, soup: BeautifulSoup) -> Dict[str, Any]:
        meta_tags = {}
        for meta in soup.find_all("meta"):
            prop = meta.get("property") or meta.get("name")
            val = meta.get("content")
            if prop and val:
                if prop.startswith("og:") or prop.startswith("twitter:"):
                    meta_tags[prop] = val
        return meta_tags
