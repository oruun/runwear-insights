"""Signal sources — non-text feeds for brand-level metric signals."""
from .base import BaseGrowthSource, BrandGrowthSnapshot
from .instagram_growth import (
    BOUTIQUE_BRANDS,
    INCUMBENT_BRANDS,
    InstagramGrowthScraper,
    MockGrowthSource,
    SocialBladeGrowthSource,
    ApifyGrowthSource,
)
from .strava_activity import (
    BOUTIQUE_CLUBS,
    INCUMBENT_CLUBS,
    StravaActivityScraper,
    MockStravaSource,
    StravaApiSource,
    StravaActivitySnapshot,
)
from .reddit_mentions import (
    RedditMentionScraper,
    MockRedditMentionSource,
    PrawRedditMentionSource,
    RedditMentionSnapshot,
)

__all__ = [
    "BaseGrowthSource", "BrandGrowthSnapshot",
    "BOUTIQUE_BRANDS", "INCUMBENT_BRANDS",
    "InstagramGrowthScraper", "MockGrowthSource",
    "SocialBladeGrowthSource", "ApifyGrowthSource",
    "BOUTIQUE_CLUBS", "INCUMBENT_CLUBS",
    "StravaActivityScraper", "MockStravaSource", "StravaApiSource",
    "StravaActivitySnapshot",
    "RedditMentionScraper", "MockRedditMentionSource",
    "PrawRedditMentionSource", "RedditMentionSnapshot",
]
