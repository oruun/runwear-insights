"""
YouTube scraper — official YouTube Data API v3 (free with quota).

Strategy:
  1. For each (brand, product) pair, search videos with high relevance
     (e.g. "Nike running shorts review").
  2. For each video, fetch top-level comments via commentThreads.list.
  3. Treat each video as one RawDoc, with its comments inlined — same
     unit of analysis as a Reddit post.

API quota notes:
  - Default daily quota is 10 000 units.
  - search.list  costs 100 units per call.
  - commentThreads.list costs 1 unit per call (returns up to 100 comments).
  So roughly 90 video searches + 1000 comment pulls per day at default tier.
  Apply at https://console.cloud.google.com/ → enable YouTube Data API v3.
"""
from __future__ import annotations

import logging
import time
from typing import Iterable, List

from tqdm import tqdm

from .. import config
from .base import BaseScraper, RawDoc

log = logging.getLogger(__name__)

try:
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    HAS_GOOGLE = True
except ImportError:
    HAS_GOOGLE = False


REVIEW_KEYWORDS = ["review", "comparison", "vs", "honest", "long-term", "after"]


class YouTubeScraper(BaseScraper):
    name = "youtube"

    def __init__(self, cfg):
        super().__init__(cfg)
        if not HAS_GOOGLE:
            raise RuntimeError(
                "google-api-python-client not installed. Run "
                "`pip install google-api-python-client`."
            )
        if not config.YOUTUBE_API_KEY:
            raise RuntimeError(
                "YOUTUBE_API_KEY missing in .env. Get a free key at "
                "https://console.cloud.google.com/ (enable YouTube Data API v3)."
            )
        self.svc = build("youtube", "v3", developerKey=config.YOUTUBE_API_KEY)

    def _search_videos(self, query: str, max_results: int = 10) -> List[dict]:
        """Return up to max_results video metadata dicts."""
        try:
            resp = self.svc.search().list(
                q=query,
                part="snippet",
                type="video",
                order="relevance",
                relevanceLanguage="en",
                maxResults=max_results,
            ).execute()
        except HttpError as exc:
            log.warning("YouTube search failed for %r: %s", query, exc)
            return []
        return resp.get("items", [])

    def _video_comments(self, video_id: str, max_comments: int = 100) -> List[str]:
        """Fetch top-level comments only; replies add noise."""
        try:
            resp = self.svc.commentThreads().list(
                videoId=video_id,
                part="snippet",
                maxResults=min(100, max_comments),
                textFormat="plainText",
                order="relevance",
            ).execute()
        except HttpError as exc:
            # 403 with reason 'commentsDisabled' is normal.
            log.debug("YouTube comments unavailable for %s: %s", video_id, exc)
            return []
        return [
            item["snippet"]["topLevelComment"]["snippet"]["textDisplay"]
            for item in resp.get("items", [])
        ]

    def _make_query(self, brand: str, product: str) -> str:
        # Bias toward review-style content where pain points surface.
        return f'{brand} {product} review'

    def collect(self) -> Iterable[RawDoc]:
        cfg = self.cfg
        seen_video_ids = set()

        # Limit search calls to keep quota use bounded.
        max_searches = getattr(cfg, "youtube_max_searches", 30)
        searches_done = 0

        # Cross product of brands × product groups, lightly debounced.
        for brand in cfg.brands:
            for product in ["shorts", "tights", "singlet", "tee", "shirt", "leggings", "vest"]:
                if searches_done >= max_searches:
                    break
                query = self._make_query(brand, product)
                searches_done += 1
                videos = self._search_videos(query, max_results=cfg.youtube_videos_per_query)

                for v in tqdm(videos, desc=f"yt:{brand}/{product}", unit="vid"):
                    vid = v["id"]["videoId"]
                    if vid in seen_video_ids:
                        continue
                    seen_video_ids.add(vid)

                    snippet = v["snippet"]
                    comments = self._video_comments(vid, max_comments=cfg.max_comments)

                    blob = "\n".join([
                        snippet["title"], snippet.get("description", ""), *comments
                    ])
                    if not self.has_brand_and_product(
                        blob, cfg.brands, config.PRODUCT_KEYWORDS
                    ):
                        continue

                    yield RawDoc(
                        id=f"youtube:{vid}",
                        platform="youtube",
                        title=snippet["title"],
                        body=snippet.get("description", ""),
                        comments=comments,
                        score=0,  # YouTube hides view/like counts in commentThreads
                        num_comments=len(comments),
                        created_utc=_iso_to_ts(snippet.get("publishedAt", "")),
                        permalink=f"https://www.youtube.com/watch?v={vid}",
                        author=snippet.get("channelTitle"),
                        matched_brands=self.find_terms(blob, cfg.brands),
                        matched_products=self.find_terms(blob, config.PRODUCT_KEYWORDS),
                        extra={
                            "channel_id": snippet.get("channelId"),
                            "channel_title": snippet.get("channelTitle"),
                            "is_review": any(k in snippet["title"].lower() for k in REVIEW_KEYWORDS),
                        },
                    )

                # Light pacing — YouTube allows ~3000 search QPS but we don't need it.
                time.sleep(0.2)
            if searches_done >= max_searches:
                break


def _iso_to_ts(s: str) -> float:
    if not s:
        return 0.0
    try:
        from datetime import datetime, timezone
        if s.endswith("Z"):
            s = s.replace("Z", "+00:00")
        return datetime.fromisoformat(s).timestamp()
    except ValueError:
        return 0.0
