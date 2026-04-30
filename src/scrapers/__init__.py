"""
Scraper registry.

To add a new scraper:
  1. Create scrapers/<platform>.py (subclass BaseScraper, implement collect()).
  2. Import + register it below.
  3. Add the platform name to config.PLATFORMS.

Downstream code only ever calls get_scraper(name).
"""
from __future__ import annotations

from typing import Dict, Type

from .base import BaseScraper, RawDoc
from .reddit import RedditScraper
from .youtube import YouTubeScraper
from .trustpilot import TrustpilotScraper

SCRAPERS: Dict[str, Type[BaseScraper]] = {
    RedditScraper.name: RedditScraper,
    YouTubeScraper.name: YouTubeScraper,
    TrustpilotScraper.name: TrustpilotScraper,
}


def get_scraper(name: str, cfg) -> BaseScraper:
    if name not in SCRAPERS:
        raise ValueError(f"Unknown scraper '{name}'. Available: {list(SCRAPERS)}")
    return SCRAPERS[name](cfg)


__all__ = ["BaseScraper", "RawDoc", "SCRAPERS", "get_scraper"]
