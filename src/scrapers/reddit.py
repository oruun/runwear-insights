"""
Reddit scraper using PRAW (the official, rate-limit-aware Python wrapper).

Same logic as v0.1; refactored into the BaseScraper interface.
"""
from __future__ import annotations

import logging
import time
from typing import Iterable, List

import praw
from prawcore.exceptions import PrawcoreException
from tqdm import tqdm

from .. import config
from .base import BaseScraper, RawDoc

log = logging.getLogger(__name__)


class RedditScraper(BaseScraper):
    name = "reddit"

    def _client(self) -> praw.Reddit:
        if not (config.REDDIT_CLIENT_ID and config.REDDIT_CLIENT_SECRET):
            raise RuntimeError(
                "Reddit credentials missing. Copy .env.example to .env and fill "
                "REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET. Register at "
                "https://www.reddit.com/prefs/apps as a 'script' app."
            )
        return praw.Reddit(
            client_id=config.REDDIT_CLIENT_ID,
            client_secret=config.REDDIT_CLIENT_SECRET,
            user_agent=config.REDDIT_USER_AGENT,
            check_for_async=False,
        )

    def _query(self, brands: List[str], products: List[str]) -> str:
        brand_clause = " OR ".join(f'"{b}"' for b in brands)
        product_clause = " OR ".join(f'"{p}"' for p in products)
        return f"({brand_clause}) ({product_clause})"

    def collect(self) -> Iterable[RawDoc]:
        cfg = self.cfg
        reddit = self._client()
        query = self._query(cfg.brands, config.PRODUCT_KEYWORDS)
        cutoff_ts = time.time() - cfg.lookback_days * 86400
        seen = set()

        for sub_name in cfg.subreddits:
            log.info("Reddit: searching r/%s", sub_name)
            try:
                results = reddit.subreddit(sub_name).search(
                    query, sort="new", time_filter="year", limit=cfg.max_posts
                )
            except PrawcoreException as exc:
                log.warning("Reddit search failed on r/%s: %s", sub_name, exc)
                continue

            for post in tqdm(results, desc=f"reddit/{sub_name}", unit="post"):
                if post.id in seen or post.created_utc < cutoff_ts:
                    continue
                seen.add(post.id)

                try:
                    post.comments.replace_more(limit=0)
                    comments = [
                        c.body for c in post.comments[: cfg.max_comments]
                        if hasattr(c, "body")
                    ]
                except PrawcoreException:
                    comments = []

                blob = "\n".join([post.title, post.selftext or "", *comments])
                if not self.has_brand_and_product(
                    blob, cfg.brands, config.PRODUCT_KEYWORDS
                ):
                    continue

                yield RawDoc(
                    id=f"reddit:{post.id}",
                    platform="reddit",
                    title=post.title,
                    body=post.selftext or "",
                    comments=comments,
                    score=int(post.score),
                    num_comments=int(post.num_comments),
                    created_utc=float(post.created_utc),
                    permalink=f"https://reddit.com{post.permalink}",
                    author=str(post.author) if post.author else None,
                    matched_brands=self.find_terms(blob, cfg.brands),
                    matched_products=self.find_terms(blob, config.PRODUCT_KEYWORDS),
                    extra={"subreddit": sub_name},
                )
