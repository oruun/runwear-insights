"""
Skeleton for adding a new platform.

Copy this file to scrapers/<platform>.py, fill in the blanks, then
register the class in scrapers/__init__.py:SCRAPERS.

Checklist for any new scraper:
  ☐ Set self.name to the platform identifier (lowercase, no spaces).
  ☐ Implement collect() as a generator yielding RawDoc.
  ☐ Apply has_brand_and_product() filter to keep precision high.
  ☐ Use platform-namespaced ids: f"{self.name}:{native_id}".
  ☐ Honor cfg.lookback_days, cfg.max_posts, cfg.max_comments.
  ☐ Wrap network calls in try/except; log warnings, never raise to caller.
  ☐ Add any new env vars to config.py + .env.example.
"""
from __future__ import annotations

from typing import Iterable

from .. import config
from .base import BaseScraper, RawDoc


class ExampleScraper(BaseScraper):
    name = "example"   # ← change to your platform name

    def collect(self) -> Iterable[RawDoc]:
        # 1) Iterate brands × products, building search queries.
        # 2) For each hit, build a text blob (title + body + comments).
        # 3) Apply self.has_brand_and_product() to drop noise.
        # 4) Yield RawDoc with normalized fields.
        # See scrapers/youtube.py for a working reference.
        return iter([])
