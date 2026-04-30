"""
Trustpilot scraper — STUB.

Status: framework provided, implementation TODO. Trustpilot's official
B2B Reviews API is paid and gated to brands reviewing their own pages.
There are two viable approaches:

  A. Apply for an API key under your brand:
     https://developers.trustpilot.com/  (Reviews API, business account)
     Pros: stable, ToS-compliant, JSON.
     Cons: 1–2 week approval, only your own brand's reviews.

  B. Web scraping the public consumer site:
     https://www.trustpilot.com/review/<brand-domain>
     Pros: no auth, all brands visible.
     Cons: violates ToS in some jurisdictions; CAPTCHA / Cloudflare on
     heavy use; needs a headed browser (Playwright) for reliability.

This stub assumes approach A (API). To implement:

  1. pip install requests
  2. Set TRUSTPILOT_API_KEY in .env
  3. Find the businessUnitId for each brand:
       GET /v1/business-units/find?name=<brand>
  4. For each unit, list reviews:
       GET /v1/business-units/{id}/reviews?perPage=100&orderBy=createdat.desc
  5. Map each review into a RawDoc.

A worked example pulling Nike Running's reviews via approach B with
Playwright is left as an exercise — see scrapers/template.py for
the fill-in skeleton.
"""
from __future__ import annotations

import logging
from typing import Iterable

from .base import BaseScraper, RawDoc

log = logging.getLogger(__name__)


class TrustpilotScraper(BaseScraper):
    name = "trustpilot"

    def collect(self) -> Iterable[RawDoc]:
        log.warning(
            "TrustpilotScraper is a stub — see scrapers/trustpilot.py "
            "for implementation guidance."
        )
        return []  # explicit no-op so the pipeline still runs end-to-end
        # When implementing, yield RawDoc(
        #     id=f"trustpilot:{review_id}",
        #     platform="trustpilot",
        #     title=review.title,
        #     body=review.text,
        #     comments=[],
        #     score=review.stars,            # 1..5
        #     num_comments=0,
        #     created_utc=review.created_at_ts,
        #     permalink=review.public_url,
        #     author=review.consumer_name,
        #     matched_brands=[brand],
        #     matched_products=self.find_terms(review.text, config.PRODUCT_KEYWORDS),
        #     extra={"stars": review.stars, "verified": review.verified},
        # )
