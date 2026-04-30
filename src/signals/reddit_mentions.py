"""
Reddit mention-frequency signal source.

Counts how often each brand name shows up in r/running (and a few related
subs) per month. Useful as a third leg of the cross-validation triangle
alongside IG follower growth and Strava activity:

  IG growth      ↗  passive aspiration  (might be paid promo)
  Strava growth  ↗  actual usage        (people who run in it)
  Reddit growth  ↗  organic discussion  (unpaid word of mouth)

When all three grow, you're seeing real momentum. When IG grows alone,
you're probably looking at an influencer push.

Backends:
  1. MockRedditMentionSource  — fabricated but story-shaped, for demos
  2. PrawRedditMentionSource  — uses the existing PRAW config to do real
                                Reddit search() calls per brand per month
"""
from __future__ import annotations

import abc
import logging
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

log = logging.getLogger(__name__)


@dataclass
class RedditMentionSnapshot:
    brand: str
    tier: str = "boutique"
    captured_iso: str = ""
    monthly_history: List[Dict] = field(default_factory=list)  # [{"month":"YYYY-MM","count":N}]
    growth_30d: float = 0.0
    growth_90d: float = 0.0
    growth_yoy: float = 0.0
    avg_sentiment: float = 0.0   # placeholder; computed by analyzer if integrated
    extra: dict = field(default_factory=dict)


class BaseRedditMentionSource(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def fetch(self, brand: str, **meta) -> RedditMentionSnapshot:
        ...


# Brands we track + ballpark mention rates 12 months ago and YoY trajectory.
# Boutiques tend to be on a steeper relative growth curve from a small base.
_BASELINE_MENTIONS: Dict[str, Dict[str, float]] = {
    # boutiques
    "Bandit":          {"start_mentions":  12,  "yoy_rate": 4.4,  "tier": "boutique"},
    "Soar":            {"start_mentions":   3,  "yoy_rate": 3.0,  "tier": "boutique"},
    "Saysky":          {"start_mentions":   5,  "yoy_rate": 4.6,  "tier": "boutique"},
    "Satisfy":         {"start_mentions":   8,  "yoy_rate": 5.0,  "tier": "boutique"},
    "District Vision": {"start_mentions":   4,  "yoy_rate": 3.5,  "tier": "boutique"},
    "Ciele":           {"start_mentions":  18,  "yoy_rate": 1.3,  "tier": "boutique"},
    "Path Projects":   {"start_mentions":  22,  "yoy_rate": 2.5,  "tier": "boutique"},
    "Tracksmith":      {"start_mentions":  85,  "yoy_rate": 0.67, "tier": "boutique"},
    "Janji":           {"start_mentions":  38,  "yoy_rate": 1.5,  "tier": "boutique"},
    # incumbents
    "Nike Running":    {"start_mentions": 1240, "yoy_rate": 0.11, "tier": "incumbent"},
    "Hoka":            {"start_mentions":  320, "yoy_rate": 0.52, "tier": "incumbent"},
    "On Running":      {"start_mentions":  180, "yoy_rate": 0.58, "tier": "incumbent"},
    "Lululemon":       {"start_mentions":   95, "yoy_rate": 0.53, "tier": "incumbent"},
    "Adidas Running":  {"start_mentions":  285, "yoy_rate": 0.12, "tier": "incumbent"},
}


# ============================================================================ #
# Mock backend
# ============================================================================ #

class MockRedditMentionSource(BaseRedditMentionSource):
    """Realistic mock: monotonic growth with noise, deterministic per brand."""
    name = "mock"

    def fetch(self, brand: str, **meta) -> RedditMentionSnapshot:
        baseline = _BASELINE_MENTIONS.get(brand, {
            "start_mentions": 10, "yoy_rate": 0.5, "tier": "boutique",
        })
        rng = random.Random(brand)
        start = baseline["start_mentions"]
        end = int(start * (1 + baseline["yoy_rate"]))

        # Generate 12 monthly counts via geometric interpolation + noise
        history: List[Dict] = []
        today = datetime.now(timezone.utc).replace(day=1)
        log_start, log_end = max(1, start), max(1, end)
        for i in range(12):
            month = (today - timedelta(days=30 * (11 - i))).strftime("%Y-%m")
            # geometric ramp
            t = i / 11
            target = log_start * ((log_end / log_start) ** t)
            jitter = 1 + (rng.random() - 0.5) * 0.35
            count = max(1, int(target * jitter))
            history.append({"month": month, "count": count})

        def pct(months_back: int) -> float:
            if months_back >= len(history):
                return 0.0
            old = history[-(months_back + 1)]["count"]
            new = history[-1]["count"]
            return round((new - old) / max(1, old), 4)

        return RedditMentionSnapshot(
            brand=brand,
            tier=baseline["tier"],
            captured_iso=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            monthly_history=history,
            growth_30d=pct(1),
            growth_90d=pct(3),
            growth_yoy=pct(11),
            avg_sentiment=round(rng.uniform(-0.3, 0.4), 2),
            extra={"source": "mock"},
        )


# ============================================================================ #
# Real PRAW backend
# ============================================================================ #

class PrawRedditMentionSource(BaseRedditMentionSource):
    """
    Uses the existing PRAW config to count brand mentions per month over the
    last year. For each brand:

      for each subreddit in SUBREDDITS:
          search(query=brand_name, time_filter="year", limit=1000)
          bin results by month → counts

    Limitations:
      • Reddit search API caps at 1000 results per query — for very common
        terms ("Nike") this saturates. We treat saturated brands as having
        their cap as a lower bound.
      • Search ranking favors relevance not recency, so monthly bins are
        approximate. For high-precision tracking, use Pushshift archives
        when available.
    """
    name = "praw"

    def __init__(self, fallback: Optional[BaseRedditMentionSource] = None):
        self.fallback = fallback or MockRedditMentionSource()
        try:
            from .. import config            # noqa: F401
            import praw                       # noqa: F401
            self._available = True
        except Exception:
            log.warning("PRAW or config not available; PrawRedditMentionSource will fall back to mock.")
            self._available = False

    def fetch(self, brand: str, **meta) -> RedditMentionSnapshot:
        if not self._available:
            return self.fallback.fetch(brand, **meta)
        try:
            return self._fetch_real(brand, **meta)
        except Exception as exc:
            log.warning("PRAW mention fetch failed for %s: %s", brand, exc)
            return self.fallback.fetch(brand, **meta)

    def _fetch_real(self, brand: str, **meta) -> RedditMentionSnapshot:
        from collections import Counter
        from .. import config
        import praw

        reddit = praw.Reddit(
            client_id=config.REDDIT_CLIENT_ID,
            client_secret=config.REDDIT_CLIENT_SECRET,
            user_agent=config.REDDIT_USER_AGENT,
            check_for_async=False,
        )
        counter: Counter = Counter()
        for sub_name in config.SUBREDDITS:
            sub = reddit.subreddit(sub_name)
            for post in sub.search(f'"{brand}"', time_filter="year", limit=1000):
                month = datetime.fromtimestamp(post.created_utc, tz=timezone.utc).strftime("%Y-%m")
                counter[month] += 1

        # Build sorted monthly history covering last 12 months
        today = datetime.now(timezone.utc).replace(day=1)
        history: List[Dict] = []
        for i in range(12):
            month = (today - timedelta(days=30 * (11 - i))).strftime("%Y-%m")
            history.append({"month": month, "count": counter.get(month, 0)})

        baseline = _BASELINE_MENTIONS.get(brand, {})
        return RedditMentionSnapshot(
            brand=brand,
            tier=baseline.get("tier", meta.get("tier", "boutique")),
            captured_iso=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            monthly_history=history,
            growth_30d=self._growth(history, 1),
            growth_90d=self._growth(history, 3),
            growth_yoy=self._growth(history, 11),
            avg_sentiment=0.0,    # left to the analyzer pipeline
            extra={"source": "praw", "subreddits": config.SUBREDDITS},
        )

    @staticmethod
    def _growth(history: List[Dict], months_back: int) -> float:
        if months_back >= len(history):
            return 0.0
        old = history[-(months_back + 1)]["count"]
        new = history[-1]["count"]
        return round((new - old) / max(1, old), 4)


# ============================================================================ #
# Orchestrator
# ============================================================================ #

class RedditMentionScraper:
    def __init__(self, source: BaseRedditMentionSource, brands: List[str]):
        self.source = source
        self.brands = brands

    def collect(self) -> List[RedditMentionSnapshot]:
        out = []
        for brand in self.brands:
            try:
                snap = self.source.fetch(brand)
                out.append(snap)
                log.info("  %-22s  %s   %4d -> %4d /mo   %+5.1f%% YoY",
                         brand, snap.tier,
                         snap.monthly_history[0]["count"] if snap.monthly_history else 0,
                         snap.monthly_history[-1]["count"] if snap.monthly_history else 0,
                         snap.growth_yoy * 100)
            except Exception as exc:
                log.warning("Mention fetch failed for %s: %s", brand, exc)
        return out


def get_default_scraper() -> RedditMentionScraper:
    return RedditMentionScraper(
        MockRedditMentionSource(),
        list(_BASELINE_MENTIONS.keys()),
    )


if __name__ == "__main__":
    import json
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    snaps = get_default_scraper().collect()
    print(json.dumps([s.__dict__ for s in snaps], indent=2, ensure_ascii=False))
