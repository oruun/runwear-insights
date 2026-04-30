"""
Pluggable scraper abstraction.

Every scraper module produces RawDoc objects. Downstream code
(analyzer, categorizer, aggregator) is platform-agnostic — it only
sees RawDoc instances, never platform-specific types.

To add a new platform:
  1. Subclass BaseScraper.
  2. Implement collect() to yield RawDoc instances.
  3. Register it in scrapers/__init__.py:SCRAPERS.

Use scrapers/template.py as a copy-paste starting point.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Iterable, List, Optional


@dataclass
class RawDoc:
    """Normalized record produced by every scraper. Source-agnostic."""
    id: str                          # platform-namespaced unique id, e.g. "reddit:1abc"
    platform: str                    # "reddit" | "youtube" | "trustpilot" | ...
    title: str
    body: str
    comments: List[str] = field(default_factory=list)
    score: int = 0                   # upvotes / likes / helpful-count
    num_comments: int = 0
    created_utc: float = 0.0         # unix seconds; 0.0 if unknown
    permalink: str = ""              # url back to the original post
    author: Optional[str] = None
    matched_brands: List[str] = field(default_factory=list)
    matched_products: List[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)  # platform-specific metadata

    @property
    def fulltext(self) -> str:
        return "\n".join(filter(None, [self.title, self.body, *self.comments]))


class BaseScraper(abc.ABC):
    """Each platform implements collect() and exposes a stable name."""

    name: str = "base"  # subclasses override

    def __init__(self, cfg):
        self.cfg = cfg

    @abc.abstractmethod
    def collect(self) -> Iterable[RawDoc]:
        """Yield RawDoc instances from the platform."""
        raise NotImplementedError

    # -------------- shared helpers --------------

    @staticmethod
    def find_terms(text: str, terms: Iterable[str]) -> List[str]:
        """Case-insensitive substring match. Returns canonical-cased hits."""
        text_l = text.lower()
        return [t for t in terms if t.lower() in text_l]

    @staticmethod
    def has_brand_and_product(
        text: str, brands: Iterable[str], products: Iterable[str]
    ) -> bool:
        """Precision filter every scraper should apply."""
        text_l = text.lower()
        return (
            any(b.lower() in text_l for b in brands)
            and any(p.lower() in text_l for p in products)
        )
