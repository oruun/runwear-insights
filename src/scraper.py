"""
Backwards-compatibility shim. v0.1 imported `from .scraper import collect`.
v0.2 splits scrapers under `src/scrapers/`. Update imports to:
    from .scrapers import get_scraper, RawDoc
"""
from __future__ import annotations
import warnings

warnings.warn(
    "src.scraper is deprecated; use src.scrapers (get_scraper / RawDoc).",
    DeprecationWarning, stacklevel=2,
)

from .scrapers import RawDoc, get_scraper  # noqa: F401  (re-export)
