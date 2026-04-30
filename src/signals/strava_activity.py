"""
Strava activity-feed signal source.

Why this matters: IG followers track aspiration ("looks cool, follow").
Strava club activity tracks actual use ("I ran 8K wearing this and tagged
the brand"). When both grow, the brand has real momentum. When IG grows
but Strava doesn't, you're probably looking at influencer-driven hype.

Each brand we track has an associated public Strava club. We measure:
  • members  — total club members (passive endorsement)
  • activities/month — runs/rides posted to the club (active use)

Backends:
  1. MockStravaSource     — fabricated but realistic; for demos.
  2. StravaApiSource      — real Strava API v3, requires OAuth + an
                            authorized app. Stub with implementation
                            guidance below.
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
class StravaActivitySnapshot:
    brand: str
    club_handle: str
    tier: str = "boutique"          # "boutique" | "incumbent"
    captured_iso: str = ""
    members: int = 0
    monthly_activities: int = 0     # average over recent 30 days
    weekly_history: List[Dict] = field(default_factory=list)   # [{"week": "2026-W14", "activities": 1234, "members": ...}]
    growth_30d: float = 0.0
    growth_90d: float = 0.0
    growth_yoy: float = 0.0
    extra: dict = field(default_factory=dict)


class BaseStravaSource(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def fetch(self, brand: str, club_handle: str, **meta) -> StravaActivitySnapshot:
        ...


# ============================================================================ #
# Brand → Strava club mapping
# ============================================================================ #
# Real Strava club URLs follow https://www.strava.com/clubs/<handle-or-id>.
# These handles are best-effort guesses; verify before using a real backend.

BOUTIQUE_CLUBS: List[Dict] = [
    {"brand": "Bandit",          "club_handle": "bandit-running",     "tier": "boutique"},
    {"brand": "Soar",            "club_handle": "soar-running",       "tier": "boutique"},
    {"brand": "Saysky",          "club_handle": "saysky-sweat-crew",  "tier": "boutique"},
    {"brand": "Satisfy",         "club_handle": "satisfy-running",    "tier": "boutique"},
    {"brand": "District Vision", "club_handle": "district-vision",    "tier": "boutique"},
    {"brand": "Ciele",           "club_handle": "ciele-athletics",    "tier": "boutique"},
    {"brand": "Path Projects",   "club_handle": "path-projects",      "tier": "boutique"},
    {"brand": "Tracksmith",      "club_handle": "tracksmith-hare-ac", "tier": "boutique"},
    {"brand": "Janji",           "club_handle": "janji-run-club",     "tier": "boutique"},
]

INCUMBENT_CLUBS: List[Dict] = [
    {"brand": "Nike Running",   "club_handle": "nike-run-club",   "tier": "incumbent"},
    {"brand": "Hoka",           "club_handle": "hoka-crew",       "tier": "incumbent"},
    {"brand": "On Running",     "club_handle": "on-running-club", "tier": "incumbent"},
    {"brand": "Lululemon",      "club_handle": "lululemon-run",   "tier": "incumbent"},
    {"brand": "Adidas Running", "club_handle": "adidas-runners",  "tier": "incumbent"},
]


# ============================================================================ #
# Mock backend
# ============================================================================ #

# Ballpark members + monthly activity baselines (best-effort estimates).
# If Strava ever gets pulled live these will be replaced.
_BASELINES: Dict[str, Dict[str, int]] = {
    "bandit-running":     {"members":  12000, "monthly_activities":  3200, "yoy_rate": 0.85},
    "soar-running":       {"members":   2800, "monthly_activities":   600, "yoy_rate": 0.50},
    "saysky-sweat-crew":  {"members":   9500, "monthly_activities":  2100, "yoy_rate": 0.60},
    "satisfy-running":    {"members":  14200, "monthly_activities":  3800, "yoy_rate": 0.95},
    "district-vision":    {"members":   4200, "monthly_activities":   800, "yoy_rate": 0.75},
    "ciele-athletics":    {"members":   8400, "monthly_activities":  1800, "yoy_rate": 0.65},
    "path-projects":      {"members":   3400, "monthly_activities":   900, "yoy_rate": 1.20},
    "tracksmith-hare-ac": {"members":  48000, "monthly_activities":  8500, "yoy_rate": 0.35},
    "janji-run-club":     {"members":   6800, "monthly_activities":  1400, "yoy_rate": 1.10},
    "nike-run-club":      {"members": 380000, "monthly_activities": 45000, "yoy_rate": 0.08},
    "hoka-crew":          {"members":  28000, "monthly_activities":  5200, "yoy_rate": 0.25},
    "on-running-club":    {"members":  18500, "monthly_activities":  3500, "yoy_rate": 0.30},
    "lululemon-run":      {"members":  95000, "monthly_activities": 12000, "yoy_rate": 0.15},
    "adidas-runners":     {"members": 142000, "monthly_activities": 16000, "yoy_rate": 0.12},
}


class MockStravaSource(BaseStravaSource):
    """Realistic-shaped fabricated Strava data for demos."""
    name = "mock"

    def fetch(self, brand: str, club_handle: str, **meta) -> StravaActivitySnapshot:
        baseline = _BASELINES.get(club_handle, {
            "members": 5000, "monthly_activities": 1000, "yoy_rate": 0.30,
        })
        rng = random.Random(club_handle)

        # Walk back 52 weeks of weekly activity counts.
        # We grow from yoy_rate^(1/52) per week with noise.
        members = baseline["members"]
        weekly_target = baseline["monthly_activities"] / 4.33
        weekly_growth = (1 + baseline["yoy_rate"]) ** (1 / 52) - 1

        history: List[Dict] = []
        today = datetime.now(timezone.utc)
        # Reverse-walk: start at today's value, divide back per-week.
        cur_acts = weekly_target
        cur_mem = members
        for w in range(52):
            week_dt = today - timedelta(weeks=w)
            iso_week = week_dt.strftime("%Y-W%V")
            history.insert(0, {
                "week": iso_week,
                "activities": int(cur_acts),
                "members": int(cur_mem),
            })
            jitter = 1 + (rng.random() - 0.5) * 0.4
            cur_acts = cur_acts / (1 + weekly_growth * jitter)
            cur_mem  = cur_mem  / (1 + weekly_growth * jitter * 0.6)  # members grow slower

        def pct(weeks_back: int) -> float:
            if weeks_back >= len(history):
                return 0.0
            old = history[-(weeks_back + 1)]["activities"]
            new = history[-1]["activities"]
            return round((new - old) / max(1, old), 4)

        return StravaActivitySnapshot(
            brand=brand,
            club_handle=club_handle,
            tier=meta.get("tier", "boutique"),
            captured_iso=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            members=members,
            monthly_activities=baseline["monthly_activities"],
            weekly_history=history,
            growth_30d=pct(4),
            growth_90d=pct(13),
            growth_yoy=pct(51),
            extra={"source": "mock"},
        )


# ============================================================================ #
# Real API backend — STUB
# ============================================================================ #

class StravaApiSource(BaseStravaSource):
    """
    Stub for Strava API v3. Quick-start when you implement:

      1. Register an app at https://www.strava.com/settings/api
      2. OAuth2 flow → access_token (refresh every 6 hours)
      3. GET /clubs/<id>  → returns name, member_count, etc.
      4. GET /clubs/<id>/activities  → recent activities (paginated)
      5. Map club_handle → numeric club id (one-time lookup; cache)

    Strava API tightly rate-limits: 100 requests / 15 min, 1000 / day.
    For weekly tracking, this is fine.

    pip install requests

    Caveats:
      - You can only see public clubs. Some brand clubs are private.
      - API doesn't return historical data; you have to poll & store.
      - Brand-affiliated clubs aren't always officially run by the brand.
    """
    name = "strava_api"

    def __init__(self, fallback: Optional[BaseStravaSource] = None):
        self.fallback = fallback or MockStravaSource()
        log.info(
            "StravaApiSource is a stub — see src/signals/strava_activity.py "
            "for implementation guidance. Falling back to %s.", self.fallback.name
        )

    def fetch(self, brand: str, club_handle: str, **meta) -> StravaActivitySnapshot:
        return self.fallback.fetch(brand, club_handle, **meta)


# ============================================================================ #
# Orchestrator
# ============================================================================ #

class StravaActivityScraper:
    def __init__(self, source: BaseStravaSource, clubs: List[Dict]):
        self.source = source
        self.clubs = clubs

    def collect(self) -> List[StravaActivitySnapshot]:
        out = []
        for meta in self.clubs:
            try:
                snap = self.source.fetch(
                    brand=meta["brand"],
                    club_handle=meta["club_handle"],
                    tier=meta.get("tier", "boutique"),
                )
                out.append(snap)
                log.info("  %-22s  %s   %d members  %d acts/mo  %+5.1f%% YoY",
                         meta["brand"], meta["tier"], snap.members,
                         snap.monthly_activities, snap.growth_yoy * 100)
            except Exception as exc:
                log.warning("Strava fetch failed for %s: %s", meta["brand"], exc)
        return out


def get_default_scraper() -> StravaActivityScraper:
    return StravaActivityScraper(MockStravaSource(), BOUTIQUE_CLUBS + INCUMBENT_CLUBS)


if __name__ == "__main__":
    import json
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    snaps = get_default_scraper().collect()
    print(json.dumps([s.__dict__ for s in snaps], indent=2, ensure_ascii=False))
