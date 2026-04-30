"""
"Signal sources" — non-text feeds that produce numeric brand-level metrics.

These are parallel to scrapers/. Where a Scraper produces RawDoc[] (text
discussions analyzed for pain points), a Signal produces metric snapshots
that capture preference shifts users don't articulate explicitly:

  • IG / TikTok follower growth = aesthetic + identity preference proxy
  • Strava commute frequency mentions = real-use signal
  • StockX premium / resale trends = scarcity/desire signal
  • Reseller index = brand momentum
  • Job postings / patent filings = supply-side signal

The first reason to add this layer: people don't write Reddit posts
saying "Nike's design is boring" — they silently follow Bandit on
Instagram instead. Aesthetic dissatisfaction shows up as audience
migration, not as complaint text. Reddit catches functional pains;
follower growth catches aesthetic / identity ones.
"""
from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List


@dataclass
class BrandGrowthSnapshot:
    """One snapshot of a brand's social-audience metrics."""
    brand: str
    handle: str
    platform: str = "instagram"
    tier: str = "boutique"            # "boutique" | "incumbent"
    founded: int = 0
    captured_iso: str = ""
    followers: int = 0
    engagement_rate: float = 0.0      # 0..1
    growth_30d: float = 0.0           # 0.045 = +4.5% over 30d
    growth_90d: float = 0.0
    growth_yoy: float = 0.0
    history: List[Dict] = field(default_factory=list)  # [{"date":"YYYY-MM","followers":int}]
    extra: dict = field(default_factory=dict)


class BaseGrowthSource(abc.ABC):
    """A backend that knows how to turn a (brand, handle) pair into a snapshot."""

    name: str = "base"

    @abc.abstractmethod
    def fetch(self, brand: str, handle: str, **meta) -> BrandGrowthSnapshot:
        ...

    @staticmethod
    def now_iso() -> str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
