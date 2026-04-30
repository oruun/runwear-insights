"""
Entry point: scrape (multi-platform) -> analyze -> aggregate (per-category).

Usage:
    python -m src.main                          # all enabled platforms, defaults
    python -m src.main --platforms reddit       # only Reddit
    python -m src.main --backend claude         # Claude for analysis
    python -m src.main --skip-scrape            # reuse last snapshot

Outputs:
    data/raw_docs.jsonl              # combined corpus from all platforms
    data/overview.json               # landing-page summary
    singlet/data.json                # category-specific dashboard payload
    tee/data.json
    tights/data.json
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import logging
from pathlib import Path
from typing import List

from . import config
from .aggregator import build_overview, build_per_category
from .analyzer import analyze_all
from .scrapers import RawDoc, get_scraper

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("runwear")

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_PATH = DATA_DIR / "raw_docs.jsonl"
OVERVIEW_PATH = DATA_DIR / "overview.json"


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--platforms", nargs="+", default=config.PLATFORMS,
                   choices=["reddit", "youtube", "trustpilot"])
    p.add_argument("--backend", choices=["local", "claude", "openai"],
                   default=config.ANALYZER_BACKEND)
    p.add_argument("--skip-scrape", action="store_true",
                   help="Reuse data/raw_docs.jsonl instead of re-scraping.")
    p.add_argument("--max-posts", type=int, default=config.MAX_POSTS_PER_SUBREDDIT)
    p.add_argument("--lookback-days", type=int, default=config.LOOKBACK_DAYS)
    return p.parse_args()


def collect_all(cfg: config.RunConfig) -> List[RawDoc]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out: List[RawDoc] = []
    for plat in cfg.platforms:
        log.info("=== Scraping platform: %s ===", plat)
        try:
            scraper = get_scraper(plat, cfg)
        except RuntimeError as exc:
            log.warning("Skipping %s: %s", plat, exc)
            continue
        for doc in scraper.collect():
            out.append(doc)

    with RAW_PATH.open("w", encoding="utf-8") as f:
        for d in out:
            f.write(json.dumps(dataclasses.asdict(d), ensure_ascii=False) + "\n")
    log.info("Wrote %d raw docs to %s", len(out), RAW_PATH)
    return out


def load_snapshot() -> List[RawDoc]:
    out: List[RawDoc] = []
    with RAW_PATH.open("r", encoding="utf-8") as f:
        for line in f:
            obj = json.loads(line)
            out.append(RawDoc(**obj))
    return out


def main() -> None:
    args = parse_args()
    cfg = config.RunConfig(
        platforms=args.platforms,
        backend=args.backend,
        max_posts=args.max_posts,
        lookback_days=args.lookback_days,
    )

    docs = load_snapshot() if (args.skip_scrape and RAW_PATH.exists()) else collect_all(cfg)

    log.info("Analyzing %d docs (backend=%s) …", len(docs), cfg.backend)
    analyzed = analyze_all(docs, cfg.backend)

    # Per-category dashboard payloads, written next to the static HTML pages.
    payloads = build_per_category(
        analyzed, brands=cfg.brands,
        pain_taxonomy=list(config.PAIN_POINT_TAXONOMY.keys()),
    )
    for cat, payload in payloads.items():
        out_path = ROOT / cat / "data.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with out_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        log.info("  %-8s -> %s  (%d docs)", cat, out_path, payload["n_docs"])

    # Top-level overview for the landing page.
    overview = build_overview(analyzed)
    with OVERVIEW_PATH.open("w", encoding="utf-8") as f:
        json.dump(overview, f, ensure_ascii=False, indent=2)
    log.info("Wrote overview -> %s", OVERVIEW_PATH)
    log.info("Open index.html (or singlet/, tee/, tights/) to view.")


if __name__ == "__main__":
    main()
