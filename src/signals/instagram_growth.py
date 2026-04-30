"""
Instagram-follower-growth signal source.

Problem: scraping IG itself is a nightmare (login walls, Cloudflare,
shifting endpoints). We provide three backends with progressively higher
reliability ↔ legality / cost trade-offs:

  1. MockGrowthSource     — fabricated but realistic; for demos / dev
  2. SocialBladeGrowthSource — scrapes socialblade.com public charts
                              (free, no auth, may break on layout change)
  3. ApifyGrowthSource    — paid Apify Instagram Profile Scraper actor
                              (most reliable, ~$0.50/1000 profiles)

All three return the same BrandGrowthSnapshot; the dashboard doesn't care
which source produced the data.

Usage:
    from src.signals.instagram_growth import (
        InstagramGrowthScraper, MockGrowthSource, BOUTIQUE_BRANDS, INCUMBENT_BRANDS,
    )
    src = MockGrowthSource()
    scraper = InstagramGrowthScraper(src, BOUTIQUE_BRANDS + INCUMBENT_BRANDS)
    snapshots = scraper.collect()
"""
from __future__ import annotations

import json
import logging
import random
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from .base import BaseGrowthSource, BrandGrowthSnapshot

log = logging.getLogger(__name__)


# Premium endurance / "boutique" brands the user explicitly listed,
# plus a couple of adjacent ones for completeness.
BOUTIQUE_BRANDS: List[Dict] = [
    {"brand": "Bandit",          "handle": "bandit.running",    "tier": "boutique", "founded": 2018},
    {"brand": "Soar",            "handle": "soarrunning",       "tier": "boutique", "founded": 2015},
    {"brand": "Saysky",          "handle": "saysky",            "tier": "boutique", "founded": 2014},
    {"brand": "Satisfy",         "handle": "satisfyrunning",    "tier": "boutique", "founded": 2015},
    {"brand": "District Vision", "handle": "districtvision",    "tier": "boutique", "founded": 2017},
    {"brand": "Ciele",           "handle": "cieleathletics",    "tier": "boutique", "founded": 2014},
    {"brand": "Path Projects",   "handle": "path_projects",     "tier": "boutique", "founded": 2017},
    {"brand": "Tracksmith",      "handle": "tracksmithrunning", "tier": "boutique", "founded": 2014},
    {"brand": "Janji",           "handle": "runjanji",          "tier": "boutique", "founded": 2012},
]

# Reference set — incumbents — so the dashboard can show the contrast.
INCUMBENT_BRANDS: List[Dict] = [
    {"brand": "Nike Running",   "handle": "nikerunning",  "tier": "incumbent", "founded": 1972},
    {"brand": "Hoka",           "handle": "hoka",         "tier": "incumbent", "founded": 2009},
    {"brand": "On Running",     "handle": "on_running",   "tier": "incumbent", "founded": 2010},
    {"brand": "Lululemon",      "handle": "lululemon",    "tier": "incumbent", "founded": 1998},
    {"brand": "Adidas Running", "handle": "adidasrunning","tier": "incumbent", "founded": 1949},
]


# ============================================================================ #
# Backend 1: Mock — for demo / development
# ============================================================================ #

class MockGrowthSource(BaseGrowthSource):
    """
    Returns realistic-shaped fabricated data. Numbers are ballpark estimates
    based on publicly visible follower counts as of early 2026; do NOT
    treat them as ground truth — for a real run, use SocialBlade or Apify.
    """
    name = "mock"

    # Ballpark follower counts for the brands we care about.
    _BASELINES: Dict[str, int] = {
        "bandit.running":    48200,
        "soarrunning":       38500,
        "saysky":            61800,
        "satisfyrunning":    89400,
        "districtvision":    74600,
        "cieleathletics":    68200,
        "path_projects":     26800,
        "tracksmithrunning": 142000,
        "runjanji":          35400,
        # incumbents
        "nikerunning":       5420000,
        "hoka":              1120000,
        "on_running":         583000,
        "lululemon":         5230000,
        "adidasrunning":     1410000,
    }

    def fetch(self, brand: str, handle: str, **meta) -> BrandGrowthSnapshot:
        base = self._BASELINES.get(handle, 25000)
        tier = meta.get("tier", "boutique")
        rng = random.Random(handle)

        # Boutiques grow much faster from a smaller base — that's the
        # whole point of this signal source.
        if tier == "boutique":
            monthly_rate = 0.025 + rng.random() * 0.045   # 2.5–7.0% monthly
            engagement   = 0.030 + rng.random() * 0.050   # 3–8% per post
        else:
            monthly_rate = 0.002 + rng.random() * 0.013   # 0.2–1.5% monthly
            engagement   = 0.005 + rng.random() * 0.010   # 0.5–1.5% per post

        # Walk backwards 12 months to reconstruct history.
        today = datetime.now(timezone.utc).replace(day=1)
        history: List[Dict] = []
        val = float(base)
        for i in range(12):
            date = (today - timedelta(days=30 * i)).strftime("%Y-%m")
            history.insert(0, {"date": date, "followers": int(val)})
            # vary per-month rate a bit
            rate = monthly_rate * (1 + (rng.random() - 0.5) * 0.4)
            val = val / (1 + rate)

        def pct_growth(months_back: int) -> float:
            old = history[-(months_back + 1)]["followers"]
            return (base - old) / max(1, old)

        return BrandGrowthSnapshot(
            brand=brand,
            handle=handle,
            platform="instagram",
            tier=tier,
            founded=meta.get("founded", 0),
            captured_iso=self.now_iso(),
            followers=base,
            engagement_rate=round(engagement, 4),
            growth_30d=round(pct_growth(1), 4),
            growth_90d=round(pct_growth(3), 4),
            growth_yoy=round(pct_growth(11), 4),
            history=history,
            extra={"source": "mock"},
        )


# ============================================================================ #
# Backend 2: SocialBlade — public follower charts, no auth, fragile
# ============================================================================ #

class SocialBladeGrowthSource(BaseGrowthSource):
    """
    Scrapes https://socialblade.com/instagram/user/<handle> for the public
    follower-history chart.

    Caveats:
      - SocialBlade rate-limits hard; sleep between requests.
      - HTML layout changes ~once a year; selectors will break.
      - Some accounts return "private" / "no data" — handled gracefully.
      - ToS gray area; check before commercial use.

    Falls back to MockGrowthSource on any failure so the pipeline doesn't
    crash mid-run.
    """
    name = "socialblade"

    BASE_URL = "https://socialblade.com/instagram/user/{handle}"
    HEADERS = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5) "
            "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15"
        ),
        "Accept-Language": "en-US,en;q=0.9",
    }

    def __init__(self, request_delay_seconds: float = 2.0,
                 fallback: Optional[BaseGrowthSource] = None):
        self.delay = request_delay_seconds
        self.fallback = fallback or MockGrowthSource()
        try:
            import requests             # noqa: F401  (import-time check)
            from bs4 import BeautifulSoup  # noqa: F401
            self._available = True
        except ImportError:
            log.warning(
                "requests + beautifulsoup4 not installed — "
                "SocialBladeGrowthSource will fall back to mock for every fetch. "
                "Install with: pip install requests beautifulsoup4"
            )
            self._available = False

    def fetch(self, brand: str, handle: str, **meta) -> BrandGrowthSnapshot:
        if not self._available:
            return self.fallback.fetch(brand, handle, **meta)

        try:
            return self._fetch_real(brand, handle, **meta)
        except Exception as exc:
            log.warning("SocialBlade fetch failed for %s: %s — falling back", handle, exc)
            return self.fallback.fetch(brand, handle, **meta)

    def _fetch_real(self, brand: str, handle: str, **meta) -> BrandGrowthSnapshot:
        import requests
        from bs4 import BeautifulSoup

        url = self.BASE_URL.format(handle=handle)
        resp = requests.get(url, headers=self.HEADERS, timeout=15)
        resp.raise_for_status()
        time.sleep(self.delay)   # be polite

        soup = BeautifulSoup(resp.text, "html.parser")

        # Current follower count (selector may need updating)
        follower_node = soup.select_one('[id="youtube-stats-header-followers"] span')
        followers = self._parse_int(follower_node.text) if follower_node else 0

        # Try to find the embedded HighCharts series for follower history.
        # SocialBlade injects a JSON config into a <script> tag. We look for
        # series data in any inline script.
        history = self._extract_history(resp.text)

        # Compute growth %
        growth_30d = self._growth(history, days=30)
        growth_90d = self._growth(history, days=90)
        growth_yoy = self._growth(history, days=365)

        return BrandGrowthSnapshot(
            brand=brand,
            handle=handle,
            platform="instagram",
            tier=meta.get("tier", "boutique"),
            founded=meta.get("founded", 0),
            captured_iso=self.now_iso(),
            followers=followers,
            engagement_rate=0.0,                # SocialBlade doesn't expose this
            growth_30d=growth_30d,
            growth_90d=growth_90d,
            growth_yoy=growth_yoy,
            history=history[-12:] if history else [],
            extra={"source": "socialblade", "url": url},
        )

    @staticmethod
    def _parse_int(text: str) -> int:
        """Parse '1.2M' / '450K' / '1,234' → int."""
        t = (text or "").strip().upper().replace(",", "")
        m = re.match(r"^([\d.]+)\s*([KM])?$", t)
        if not m:
            return 0
        n = float(m.group(1))
        return int(n * {"K": 1_000, "M": 1_000_000}.get(m.group(2), 1))

    @staticmethod
    def _extract_history(html: str) -> List[Dict]:
        """Best-effort: pull [{date, followers}] out of inline series JSON."""
        # SocialBlade format varies; this is a permissive extractor.
        m = re.search(r'series:\s*\[\{[^}]*data:\s*(\[\[.+?\]\])', html, re.DOTALL)
        if not m:
            return []
        try:
            raw = json.loads(m.group(1))
        except Exception:
            return []
        out = []
        for ts_ms, value in raw:
            try:
                date = datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).strftime("%Y-%m")
                out.append({"date": date, "followers": int(value)})
            except Exception:
                continue
        # collapse to monthly (last value per month)
        seen: Dict[str, int] = {}
        for row in out:
            seen[row["date"]] = row["followers"]
        return [{"date": d, "followers": v} for d, v in sorted(seen.items())]

    @staticmethod
    def _growth(history: List[Dict], days: int) -> float:
        if not history or len(history) < 2:
            return 0.0
        latest = history[-1]["followers"]
        # find the closest history point ~`days` ago
        target_idx = max(0, len(history) - 1 - max(1, days // 30))
        old = history[target_idx]["followers"]
        return round((latest - old) / max(1, old), 4)


# ============================================================================ #
# Backend 3: Apify (paid, most reliable) — STUB
# ============================================================================ #

class ApifyGrowthSource(BaseGrowthSource):
    """
    Stub for Apify's "Instagram Profile Scraper" actor (apify/instagram-profile-scraper).
    Costs ~$0.50 per 1000 profiles, returns clean structured JSON. Implement
    when you need production-grade reliability.

    Quick start when implementing:
        pip install apify-client
        from apify_client import ApifyClient
        client = ApifyClient(os.getenv("APIFY_TOKEN"))
        run = client.actor("apify/instagram-profile-scraper").call(
            run_input={"usernames": [handle]},
        )
        for item in client.dataset(run["defaultDatasetId"]).iterate_items():
            ... build BrandGrowthSnapshot from item ...
    """
    name = "apify"

    def __init__(self, fallback: Optional[BaseGrowthSource] = None):
        self.fallback = fallback or MockGrowthSource()
        log.info(
            "ApifyGrowthSource is a stub — see src/signals/instagram_growth.py "
            "for implementation guidance. Falling back to %s.", self.fallback.name
        )

    def fetch(self, brand: str, handle: str, **meta) -> BrandGrowthSnapshot:
        return self.fallback.fetch(brand, handle, **meta)


# ============================================================================ #
# Orchestrator
# ============================================================================ #

class InstagramGrowthScraper:
    """Pulls one BrandGrowthSnapshot per (brand, handle) pair."""

    def __init__(self, source: BaseGrowthSource, brands: List[Dict]):
        self.source = source
        self.brands = brands

    def collect(self) -> List[BrandGrowthSnapshot]:
        out: List[BrandGrowthSnapshot] = []
        for meta in self.brands:
            try:
                snap = self.source.fetch(
                    brand=meta["brand"],
                    handle=meta["handle"],
                    tier=meta.get("tier", "boutique"),
                    founded=meta.get("founded", 0),
                )
                out.append(snap)
                log.info("  %-22s  %s   %d followers   %+5.1f%% YoY",
                         meta["brand"], meta["tier"], snap.followers,
                         snap.growth_yoy * 100)
            except Exception as exc:
                log.warning("Failed to fetch %s: %s", meta["brand"], exc)
        return out


def get_default_scraper() -> InstagramGrowthScraper:
    """Convenience for `python -m src.signals.instagram_growth` usage."""
    return InstagramGrowthScraper(MockGrowthSource(), BOUTIQUE_BRANDS + INCUMBENT_BRANDS)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    snapshots = get_default_scraper().collect()
    out = [s.__dict__ for s in snapshots]
    print(json.dumps(out, indent=2, ensure_ascii=False))
