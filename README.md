# runwear-insights v0.3

Single-page integrated dashboard that answers one question at a glance:
**what do runners need most right now from their apparel?**

Mines Reddit + YouTube + Trustpilot for discussions of running tops and
bottoms, classifies each into a product category (singlet / tee /
shorts-tights), then ranks pain points across all of them by an
opportunity score (frequency × negativity × brand-spread).

**One URL. One page. One scannable Top-Needs panel at the top.**

## What you see

```
┌─ Header ─────────────────────────────────────────────────────────┐
│  Runwear Insights · what runners need most right now              │
│  [Category ▾] [Source ▾] [Brand ▾] [Reset]                        │
├──────────────────────────────────────────────────────────────────┤
│  🎯 TOP UNMET NEEDS  (ranked, 6 cards)                            │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐            │
│  │ #1   │ │ #2   │ │ #3   │ │ #4   │ │ #5   │ │ #6   │            │
│  │Chafing│ │Odor  │ │See-  │ │Ride- │ │Durab.│ │Seams │            │
│  │ 100   │ │ 96   │ │through│ │up    │ │ 64   │ │ 54   │            │
│  │tights │ │tee   │ │singlet│ │tights│ │      │ │      │            │
│  │+singlet│ │+singlet│ │+tights│ │      │ │      │ │      │            │
│  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘ └──────┘            │
├──────────────────────────────────────────────────────────────────┤
│  pain bar chart · brand × pain matrix · sentiment trend · quotes  │
└──────────────────────────────────────────────────────────────────┘
```

Click any need card → quotes filter to that pain. Pick a category from the
header dropdown → everything (top needs, charts, matrix, quotes) re-scopes
to that category alone.

## Opportunity score

```
score = freq_norm × negativity × (1 + brand_spread)
where
  freq_norm   = sqrt(count / max_count)         # diminishing returns on volume
  negativity  = max(0, -avg_sentiment)          # only negative side scores
  brand_spread = std-dev across per-brand mean sentiment
```

Then squashed to 0..100. **High score = many runners complain, complain
hard, and at least one brand has cracked it.** That gap is the opportunity.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# fill REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET / YOUTUBE_API_KEY

python -m src.main                         # default = local NLP, all platforms
python -m src.main --backend claude        # use Claude for richer summaries

# open in browser:
open index.html
```

The page tries to fetch `data.json` on load; if that's missing it falls
back to inline mock data so the demo always works.

## Architecture

```
   Reddit  ┐
   YouTube ├─► RawDoc[] ─► Analyzer ─► AnalyzedDoc[] ─► Categorizer ─► Aggregator
   Trustpilot┘                         (local /                              │
   (BaseScraper subclasses)             Claude /                             │
                                        OpenAI)                              ▼
                                                                        data.json
                                                                             │
                                                                             ▼
                                                              index.html (this page)
```

## Adding a platform

```python
# src/scrapers/my_platform.py
from .base import BaseScraper, RawDoc

class MyPlatformScraper(BaseScraper):
    name = "myplatform"
    def collect(self):
        for item in self._fetch():
            yield RawDoc(id=f"myplatform:{item.id}", platform="myplatform", ...)
```

Then register it in `src/scrapers/__init__.py:SCRAPERS`. Full skeleton in
`src/scrapers/template.py`.

## Backends

| Backend | Cost | Speed | Quality | Setup |
|---|---|---|---|---|
| `local` | $0 | fastest | good for known pain points | none |
| `claude` | per-token | medium | best for novel themes & quotes | ANTHROPIC_API_KEY |
| `openai` | per-token | medium | comparable | OPENAI_API_KEY |

## Compliance

- Reddit via PRAW (official API, OAuth, rate limits).
- YouTube via Data API v3 (free 10k units/day).
- Trustpilot stub — recommended path is the official Reviews API.
- Stores only public post bodies + permalinks. Quotes always link back.
- Don't redistribute `data/raw_docs.jsonl`.

## Regenerating the static page

```bash
python build_pages.py     # rebuilds index.html + data.json (mock)
```

Edit `build_pages.py:PROFILES` to tweak the synthetic seed data.
