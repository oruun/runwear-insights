"""
Aggregate AnalyzedDoc[] into the integrated dashboard payload.

Schema (data.json):
{
  "generated_at": str,
  "n_docs_total": int,
  "brands_tracked": [str],
  "platforms": [{"platform": str, "count": int}],
  "categories_meta": [{"key", "label", "emoji", "color"}],
  "top_needs": [{
      "pain_point", "count", "avg_sentiment",
      "categories": [{"category", "count"}],
      "primary_category",
      "brand_spread", "worst_brand", "worst_brand_sent",
      "best_brand", "best_brand_sent",
      "opportunity_score" (0..100)
  }],
  "brand_matrix": [{"brand", "pain_point", "category", "count", "avg_sentiment"}],
  "sentiment_timeline": [{"month", "brand", "avg_sentiment", "n"}],
  "quotes": [...],
  "per_category": {cat: {n_docs, pain_points, brand_matrix, sentiment_timeline, quotes}}
}

Headline metric is opportunity_score:
    score = freq_norm × negativity × (1 + brand_sentiment_spread)
where
    freq_norm   = sqrt(count / max_count)         # diminishing volume
    negativity  = max(0, -avg_sentiment)          # only negative side counts
    spread      = pstdev across per-brand means   # high = differentiable
Then squashed to 0..100 via /0.6 cap.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import datetime
from statistics import mean, pstdev
from typing import Dict, List

from .analyzer import AnalyzedDoc
from .categorizer import CATEGORY_ORDER, category_label

CATEGORY_META = [
    {"key": "shoes",    "label": "Running Shoes",      "emoji": "👟", "color": "#56d364"},
    {"key": "tights",   "label": "Shorts & Tights",    "emoji": "🩳", "color": "#ff9b56"},
    {"key": "tee",      "label": "Short-sleeve Tees",  "emoji": "👕", "color": "#bc8cff"},
    {"key": "singlet",  "label": "Singlets & Tanks",   "emoji": "🎽", "color": "#58a6ff"},
    {"key": "socks",    "label": "Socks",              "emoji": "🧦", "color": "#ff7eb6"},
    {"key": "vest",     "label": "Vests & Hydration",  "emoji": "🦺", "color": "#ffd166"},
    {"key": "cap",      "label": "Caps & Hats",        "emoji": "🧢", "color": "#f0883e"},
    {"key": "headwear", "label": "Headwear & Buffs",   "emoji": "🪖", "color": "#06b6d4"},
]


def _bucket_month(iso: str) -> str:
    return iso[:7] if iso else "unknown"


def _opportunity_score(count: int, max_count: int,
                       avg_sentiment: float, brand_spread: float) -> int:
    freq_norm = math.sqrt(count / max(1, max_count))
    negativity = max(0.0, -avg_sentiment)
    spread_factor = 1.0 + min(0.6, brand_spread)
    raw = freq_norm * negativity * spread_factor
    return int(round(min(1.0, raw / 0.6) * 100))


def _per_category_payload(docs: List[AnalyzedDoc]) -> Dict:
    """Per-category stats used by the secondary breakdown view."""
    pain_counter: Counter = Counter()
    pain_sentiment: defaultdict = defaultdict(list)
    matrix_count: defaultdict = defaultdict(int)
    matrix_sentiment: defaultdict = defaultdict(list)
    timeline: defaultdict = defaultdict(list)
    quotes_out: List[Dict] = []

    for d in docs:
        for pp in d.pain_points or ["Uncategorized"]:
            pain_counter[pp] += 1
            pain_sentiment[pp].append(d.sentiment)
            matrix_count[(d.brand, pp)] += 1
            matrix_sentiment[(d.brand, pp)].append(d.sentiment)
        timeline[(_bucket_month(d.created_iso), d.brand)].append(d.sentiment)
        if d.quote:
            quotes_out.append({
                "id": d.id,
                "platform": d.platform,
                "category": d.primary_category,
                "brand": d.brand,
                "pain_points": d.pain_points,
                "sentiment": d.sentiment,
                "quote": d.quote,
                "permalink": d.permalink,
                "score": d.score,
                "created_iso": d.created_iso,
            })

    pain_points_out = [
        {"category": cat, "count": pain_counter[cat],
         "avg_sentiment": round(mean(pain_sentiment[cat]), 3) if pain_sentiment[cat] else 0.0}
        for cat in sorted(pain_counter, key=pain_counter.get, reverse=True)
    ]
    bm_out = [
        {"brand": b, "pain_point": p,
         "category": docs[0].primary_category if docs else None,
         "count": n,
         "avg_sentiment": round(mean(matrix_sentiment[(b, p)]), 3)}
        for (b, p), n in sorted(matrix_count.items(), key=lambda kv: -kv[1])
    ]
    tl_out = [
        {"month": m, "brand": b,
         "avg_sentiment": round(mean(scores), 3), "n": len(scores)}
        for (m, b), scores in sorted(timeline.items())
    ]
    return {
        "n_docs": len(docs),
        "pain_points": pain_points_out,
        "brand_matrix": bm_out,
        "sentiment_timeline": tl_out,
        "quotes": quotes_out[:200],
    }


def build_combined(
    docs: List[AnalyzedDoc],
    brands: List[str],
    pain_taxonomy: List[str],   # accepted for API compat; not used directly
) -> Dict:
    """The integrated dashboard payload. See module docstring."""
    # Slice docs by category so per-category section is correct.
    by_cat: Dict[str, List[AnalyzedDoc]] = {c: [] for c in CATEGORY_ORDER}
    for d in docs:
        for c in d.categories or []:
            if c in by_cat:
                by_cat[c].append(d)
    per_category = {c: _per_category_payload(items) for c, items in by_cat.items()}

    # Combined matrix + quotes (tagged with category).
    all_matrix: List[Dict] = []
    all_quotes: List[Dict] = []
    pain_agg: defaultdict = defaultdict(lambda: {
        "count": 0, "weighted_sent_sum": 0.0,
        "by_category": defaultdict(int),
        "by_brand_sentiments": defaultdict(list),
    })
    for cat, sub in per_category.items():
        for m in sub["brand_matrix"]:
            mm = dict(m); mm["category"] = cat
            all_matrix.append(mm)
            pain_agg[m["pain_point"]]["by_brand_sentiments"][m["brand"]].append(m["avg_sentiment"])
        for p in sub["pain_points"]:
            agg = pain_agg[p["category"]]
            agg["count"] += p["count"]
            agg["weighted_sent_sum"] += p["avg_sentiment"] * p["count"]
            agg["by_category"][cat] += p["count"]
        for q in sub["quotes"]:
            qq = dict(q); qq["category"] = qq.get("category") or cat
            all_quotes.append(qq)

    # Top Needs ranking
    top_needs: List[Dict] = []
    if pain_agg:
        max_count = max(a["count"] for a in pain_agg.values())
        for pain, agg in pain_agg.items():
            avg_sent = agg["weighted_sent_sum"] / max(1, agg["count"])
            brand_means = {b: mean(s) for b, s in agg["by_brand_sentiments"].items() if s}
            spread = pstdev(brand_means.values()) if len(brand_means) > 1 else 0.0
            worst = min(brand_means, key=brand_means.get) if brand_means else None
            best  = max(brand_means, key=brand_means.get) if brand_means else None
            cat_breakdown = sorted(
                [{"category": c, "count": n} for c, n in agg["by_category"].items()],
                key=lambda x: -x["count"],
            )
            top_needs.append({
                "pain_point": pain,
                "count": agg["count"],
                "avg_sentiment": round(avg_sent, 3),
                "categories": cat_breakdown,
                "primary_category": cat_breakdown[0]["category"] if cat_breakdown else None,
                "brand_spread": round(spread, 3),
                "worst_brand": worst,
                "worst_brand_sent": round(brand_means[worst], 3) if worst else None,
                "best_brand": best,
                "best_brand_sent": round(brand_means[best], 3) if best else None,
                "opportunity_score": _opportunity_score(agg["count"], max_count, avg_sent, spread),
            })
        top_needs.sort(key=lambda p: -p["opportunity_score"])

    # Combined timeline = weighted average across categories
    combined_tl: defaultdict = defaultdict(list)
    for sub in per_category.values():
        for t in sub["sentiment_timeline"]:
            combined_tl[(t["month"], t["brand"])].append((t["avg_sentiment"], t["n"]))
    timeline_out = [
        {
            "month": m, "brand": b,
            "avg_sentiment": round(
                sum(s * n for s, n in scores) / max(1, sum(n for _, n in scores)), 3
            ),
            "n": sum(n for _, n in scores),
        }
        for (m, b), scores in sorted(combined_tl.items())
    ]

    platform_counter: Counter = Counter(d.platform for d in docs)
    return {
        "generated_at": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_docs_total": len(docs),
        "brands_tracked": brands,
        "platforms": [{"platform