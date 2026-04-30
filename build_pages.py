"""
Generate the single-page integrated dashboard:

  /index.html      # one page, headlines "what runners need most" + filters
  /data.json       # combined payload (mock; overwritten by Python pipeline)

Headline metric: Opportunity Score per pain point, computed across ALL
product categories. Score = frequency * negativity * brand-spread, then
normalized to 0-100. The page leads with the top-5 ranked needs.
"""
from __future__ import annotations

import json
import math
import random
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, pstdev

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.signals import (
    InstagramGrowthScraper, MockGrowthSource,
    BOUTIQUE_BRANDS, INCUMBENT_BRANDS,
    StravaActivityScraper, MockStravaSource,
    BOUTIQUE_CLUBS, INCUMBENT_CLUBS,
    RedditMentionScraper, MockRedditMentionSource,
)

ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------- #
# Mock data factory
# ---------------------------------------------------------------------------- #

BRANDS = [
    "Nike", "Adidas", "Under Armour", "Puma",
    "Hoka", "Asics", "Saucony", "Brooks", "New Balance", "Mizuno", "On",
    "Tracksmith", "Janji", "Bandit", "Path Projects", "Ciele",
    "Patagonia", "Lululemon", "Outdoor Research",
    "Salomon", "Ultimate Direction", "Nathan", "CamelBak",
    "Smartwool", "Injinji", "Balega", "Darn Tough", "Feetures",
    "Stance", "Bombas", "Swiftwick",
    "Buff", "Naroo", "Headsweats", "Boco",
]

# Per-category pain-point profiles. Same data as v0.2 — the integration
# is now done in build_combined_payload() rather than across pages.
PROFILES = {
    "singlet": {
        "label": "Singlets & Tanks",
        "pain_points": [
            ("Chafing",                  198, -0.71),
            ("Transparency / See-through", 142, -0.55),
            ("Fit & Sizing",             165, -0.18),
            ("Odor Retention",           134, -0.62),
            ("Breathability",            121,  0.08),
            ("Durability",                98, -0.35),
            ("Price / Value",             87, -0.32),
            ("Seams / Stitching",         76, -0.51),
            ("Visibility / Reflectivity", 41,  0.12),
        ],
        "quotes": [
            ("Tracksmith", "Chafing", -0.78, "The Twilight singlet rubs raw at the armhole binding by mile 8 every single time. Body Glide doesn't fix it."),
            ("Nike", "Transparency / See-through", -0.85, "AeroSwift singlet in white is essentially see-through when it gets sweaty. Had to throw mine out."),
            ("Janji", "Breathability", 0.62, "The Runpaca tank is the lightest, most breathable thing I've worn. Disappears on you."),
            ("Under Armour", "Odor Retention", -0.81, "Tech tank has a permanent chemical-funk smell after about 10 washes."),
            ("Path Projects", "Chafing", 0.55, "Sykes singlet's bonded seams are a game changer — first chafe-free 50K I've had."),
            ("Tracksmith", "Price / Value", -0.65, "$80 for a singlet that pills after 5 wears. Beautiful design, terrible cost-per-wear."),
            ("Adidas", "Seams / Stitching", -0.58, "Adizero singlet's neck seam digs in around mile 5. Why does no one test these on actual runs?"),
            ("Lululemon", "Fit & Sizing", 0.32, "Metal Vent Tech finally fits an actual runner's torso — long enough, narrow at the waist."),
            ("Brooks", "Breathability", 0.45, "Distance Tank is the unsung hero of summer training. Mesh panels are perfectly placed."),
            ("On", "Transparency / See-through", -0.55, "Race Singlet white version is comically transparent under stadium lights."),
        ],
    },
    "tee": {
        "label": "Short-sleeve Tees",
        "pain_points": [
            ("Odor Retention",           241, -0.68),
            ("Fit & Sizing",             218, -0.22),
            ("Chafing",                  175, -0.55),
            ("Breathability",            162, -0.05),
            ("Durability",               148, -0.42),
            ("Seams / Stitching",        119, -0.51),
            ("Pockets",                   88, -0.18),
            ("Price / Value",             95, -0.38),
            ("Weather Performance",       62,  0.12),
        ],
        "quotes": [
            ("Under Armour", "Odor Retention", -0.88, "Iso-Chill tee. I have washed this shirt seven times with vinegar soaks and it still reeks."),
            ("Nike", "Fit & Sizing", -0.42, "Miler tee runs SHORT in the torso. Untucks itself by the second mile if you're tall."),
            ("Tracksmith", "Durability", 0.61, "Harrier tee from 2019 is still going. The wool blend doesn't stink and the stitching has held."),
            ("Adidas", "Chafing", -0.65, "Supernova tee — the underarm seam is brutal on a long run. Bandaids required every time."),
            ("Brooks", "Breathability", 0.58, "Distance Short Sleeve in summer is excellent. Mesh under arms, fabric stays cool."),
            ("Lululemon", "Price / Value", -0.41, "$78 Metal Vent that pilled at the shoulders after a marathon block."),
            ("On", "Fit & Sizing", -0.32, "Performance-T cuts very tight under the arms. I sized up and now the body is too long."),
            ("Janji", "Durability", 0.52, "Middle T has held color and shape after a year of weekly wash cycles."),
            ("Patagonia", "Weather Performance", 0.71, "Capilene Cool Lightweight is the only tee I trust under a vest in the cold + wet."),
            ("Bandit", "Pockets", -0.35, "Why no back pocket on the running tee? Trail runners want gel storage."),
        ],
    },
    "tights": {
        "label": "Shorts & Tights",
        "pain_points": [
            ("Pockets",                  312, -0.41),
            ("Ride-up / Slip-down",      258, -0.62),
            ("Chafing",                  248, -0.58),
            ("Waistband",                201, -0.31),
            ("Fit & Sizing",             196, -0.18),
            ("Durability",               165, -0.45),
            ("Compression",              132,  0.18),
            ("Transparency / See-through",118, -0.71),
            ("Price / Value",            108, -0.39),
        ],
        "quotes": [
            ("Nike", "Pockets", -0.78, "Stride 7\" shorts: the waistband pocket is decorative. My phone bounces out by mile 3 every time."),
            ("Lululemon", "Transparency / See-through", -0.72, "Wunder Train tights in light grey go fully sheer when I bend. Returned them."),
            ("Janji", "Pockets", 0.82, "Six pockets. Six. I don't lose anything on long runs anymore — gels, keys, phone, all secure and zero bounce."),
            ("Path Projects", "Chafing", 0.71, "Sykes 5\" with the liner is the best ultra short. Chafe-free at 50 miles."),
            ("Nike", "Ride-up / Slip-down", -0.62, "AeroSwift halfs ride up so badly I have to pull them down every kilometer."),
            ("On", "Price / Value", -0.65, "Movement shorts are $89 and the inner liner started fraying after a month."),
            ("Adidas", "Chafing", -0.51, "Adizero shorts inner seam runs right across the inner thigh. Bloody mess by 10K."),
            ("Brooks", "Fit & Sizing", 0.58, "Brooks Source 5\" finally nailed the inseam range. Medium fits like medium should."),
            ("Tracksmith", "Compression", 0.52, "Session shorts have just enough compression without going full sausage casing."),
            ("Under Armour", "Waistband", -0.58, "HeatGear tights' waistband rolls down on every long run."),
            ("Patagonia", "Durability", 0.74, "Strider Pro shorts I bought in 2020 are still going. Repair program even fixed a torn pocket free."),
            ("Lululemon", "Pockets", 0.45, "Fast and Free's drop-in pockets are the best-kept secret — phone, keys, two gels, no bounce."),
        ],
    },

    # ---------------- v0.4: 5 new categories ---------------- #
    "shoes": {
        "label": "Running Shoes",
        "pain_points": [
            ("Foam Durability",        412, -0.62),
            ("Sizing Inconsistency",   368, -0.45),
            ("Outsole Wear",           324, -0.71),
            ("Heel Lockdown",          287, -0.38),
            ("Width / Fit",            254, -0.42),
            ("Price Inflation",        231, -0.55),
            ("Carbon Plate Stiffness", 172, -0.18),
            ("Heel Collar Bite",       143, -0.51),
            ("Wet Traction",            98, -0.32),
        ],
        "quotes": [
            ("Nike",        "Outsole Wear",           -0.85, "Vaporfly 3 outsole was gone at 180 miles. $260 for one marathon's worth of tread."),
            ("Hoka",        "Foam Durability",        -0.71, "Mach X felt like a brick at 280 miles. PEBA dies way faster than EVA and nobody warns you."),
            ("Asics",       "Sizing Inconsistency",   -0.42, "Novablast 4 in my usual 9 ran a half size small. Had to exchange after the first run."),
            ("Brooks",      "Width / Fit",             0.55, "Ghost 16 in 2E width finally fits without crushing my forefoot. Five years late but I'll take it."),
            ("Saucony",     "Foam Durability",        -0.55, "Endorphin Pro 4 felt amazing for 200 miles, then suddenly compressed. No warning, no taper."),
            ("On",          "Heel Lockdown",          -0.48, "Cloudmonster heel slips even with runner's loop. The collar shape is too rounded."),
            ("New Balance", "Width / Fit",             0.65, "SC Trainer in 2E is the only carbon racer that fits a real wide foot. Bless NB for not pretending wide feet don't exist."),
            ("Adidas",      "Carbon Plate Stiffness", -0.38, "Adios Pro 3 plate is too aggressive for daily runs. Almost no flex on easy days."),
            ("Puma",        "Price Inflation",        -0.62, "Deviate Nitro Elite at $260 is wild for a mid-tier carbon plate shoe."),
            ("Mizuno",      "Heel Collar Bite",       -0.55, "Wave Rebellion Pro 3 heel collar bit my Achilles for 50 miles before breaking in. Returns window closed."),
            ("Saucony",     "Wet Traction",            0.45, "Ride 17 outsole grips on wet sidewalk surprisingly well. Not slipping anymore in Seattle rain."),
            ("Nike",        "Foam Durability",        -0.78, "Pegasus Premium ZoomX zone compressed flat at 220 miles. ZoomX is a marketing fairy tale at this point."),
        ],
    },

    "cap": {
        "label": "Caps & Hats",
        "pain_points": [
            ("Sweat Drip Into Eyes",     142, -0.65),
            ("Salt Staining",             98, -0.52),
            ("Ponytail Compatibility",    87, -0.48),
            ("Fit / Sizing",              76, -0.32),
            ("Brim Floppiness",           64, -0.41),
            ("Compressibility",           52, -0.28),
            ("Reflectivity",              43, -0.22),
            ("Breathability",             38,  0.05),
            ("Strap Chafing",             29, -0.45),
        ],
        "quotes": [
            ("Headsweats",        "Sweat Drip Into Eyes", -0.78, "Race Hat sweat band is supposed to absorb but it just drips into my eyes by 5K. The whole point of the cap defeated."),
            ("Janji",             "Ponytail Compatibility", 0.62, "Trail Cap finally has a back opening that works with a ponytail. Most brands ignore women entirely."),
            ("Nike",              "Salt Staining",          -0.55, "AeroBill black cap looks tie-dyed white after one summer. No washing fixes it."),
            ("Boco",              "Compressibility",         0.58, "Pliable Tech can fold flat for a vest pocket. Why isn't this standard on every trail cap?"),
            ("Outdoor Research",  "Sun Protection",          0.71, "Echo Sun Hoodie + Cap combo is the real summer hack for high-altitude UV exposure."),
            ("Nathan",            "Strap Chafing",          -0.65, "Performance Cap rear strap rubbed a sore behind my ear during a marathon. Should be soft padding."),
            ("Patagonia",         "Brim Floppiness",        -0.42, "Duckbill Cap brim collapses after one wash cycle. Used to hold shape for years."),
            ("Path Projects",     "Fit / Sizing",           -0.38, "Trail Cap only comes in one size. Doesn't fit small heads, falls forward when running."),
            ("Tracksmith",        "Reflectivity",           -0.32, "Harrier Cap has zero reflective. For a brand all about evening Boston runs that's a real miss."),
            ("Ciele",             "Sweat Drip Into Eyes",    0.45, "GOCap actually wicks better than Nike or Headsweats. Not perfect but noticeably less drip into the eyes."),
        ],
    },

    "socks": {
        "label": "Socks",
        "pain_points": [
            ("Toe Blistering",            198, -0.71),
            ("Heel Slip-Down",            165, -0.58),
            ("Toe-Seam Friction",         143, -0.55),
            ("Durability (Holes)",        121, -0.62),
            ("Compression Tightness",      98, -0.31),
            ("Cushion Thickness Match",    87, -0.18),
            ("Wool vs Synthetic Smell",    76, -0.42),
            ("Price per Pair",             65, -0.55),
            ("Sizing Granularity",         43, -0.38),
        ],
        "quotes": [
            ("Injinji",     "Toe Blistering",         0.78, "Toe socks ended my marathon blister problem. Took two pairs to get used to but worth it."),
            ("Balega",      "Toe-Seam Friction",      0.62, "Hidden Comfort seam is barely noticeable. Best non-toe option I've tried in 8 years."),
            ("Smartwool",   "Durability (Holes)",    -0.71, "Run Targeted Cushion at $25 a pair, holes in the heel by month 3. Cost-per-mile is brutal."),
            ("Stance",      "Compression Tightness", -0.45, "Run Light Tab compression is too tight at the calf. Left a red ring after a 10K."),
            ("Bombas",      "Heel Slip-Down",        -0.55, "Performance Run no-show drops below the heel by mile 2. Defeats the whole no-show point."),
            ("Darn Tough",  "Durability (Holes)",     0.71, "Coolmax Vertex still going strong after 18 months of weekly runs. Lifetime warranty actually honored when I tested it."),
            ("Feetures",    "Toe Blistering",         0.55, "Elite Light Cushion targeted compression actually reduces hot spots. Took me 5 pairs of trial-and-error to find."),
            ("CEP",         "Compression Tightness", -0.38, "Run Compression at the calf is too tight for me but loose at the foot. No segmentation in sizing."),
            ("Saucony",     "Cushion Thickness Match", 0.32, "Performance No-Show is finally a 'medium' cushion that doesn't feel like a brick under the metatarsals."),
            ("Swiftwick",   "Sizing Granularity",    -0.42, "ASPIRE Twelve only comes in S/M/L/XL. My foot is between sizes and ends up bunching up at the toe box."),
        ],
    },

    "vest": {
        "label": "Vests & Hydration",
        "pain_points": [
            ("Bouncing",                 187, -0.68),
            ("Bottle / Flask Drip",      154, -0.55),
            ("Underarm Chafing",         121, -0.71),
            ("Pocket Access On The Run", 132, -0.45),
            ("Drying Time",               98, -0.42),
            ("Capacity Right-sizing",     87, -0.18),
            ("Front Zipper Rubbing",      76, -0.52),
            ("Back Storage Reach",        54, -0.31),
            ("Wind Vest Bulk",            43, -0.38),
        ],
        "quotes": [
            ("Salomon",            "Bouncing",                 -0.65, "ADV Skin 12 even with all straps tightened bounces with a full bladder. The cinch can't go small enough for slim torsos."),
            ("Ultimate Direction", "Bottle / Flask Drip",      -0.55, "FastDraw soft flask tops dribble down my chest. Lost half a flask in 30 minutes mid-race."),
            ("Nathan",             "Underarm Chafing",         -0.78, "Pinnacle 12L mesh chewed my underarms raw at hour 4 of the 50K. Had to abandon."),
            ("Path Projects",      "Pocket Access On The Run",  0.65, "Trekr Vest front pockets I can actually reach into without stopping. Simple done right."),
            ("Patagonia",          "Drying Time",               0.58, "Slope Runner Endurance dries by next morning even after a soaked race. Game-changer for back-to-back days."),
            ("Nathan",             "Wind Vest Bulk",           -0.42, "VaporKrar Wind Vest packs to the size of an apple. Fits in a shoe pocket. Why don't more brands do this?"),
            ("Janji",              "Front Zipper Rubbing",     -0.61, "Microlight Vest zipper pull rubbed my collarbone raw in 15 miles. Small pull, big problem."),
            ("CamelBak",           "Capacity Right-sizing",     0.32, "Octane Dart 5L is the right size for a 3-hour trail run. Smaller than expected works better."),
            ("Salomon",            "Back Storage Reach",       -0.41, "Sense Pro 5 back pocket I can't reach without taking the vest off. Useless for emergency layer."),
            ("Ultimate Direction", "Bouncing",                  0.55, "Mountain Vest 6.0 sits surprisingly stable for a $160 vest. Adjustments actually work for slim and medium torsos both."),
        ],
    },

    "headwear": {
        "label": "Headwear & Buffs",
        "pain_points": [
            ("Breathing Through Fabric",  165, -0.71),
            ("Slipping Off Face",         132, -0.62),
            ("Glasses Fogging",           121, -0.65),
            ("Drying Time",                98, -0.45),
            ("Beard / Hair Catching",      76, -0.42),
            ("Multi-Use Reality vs Hype",  65, -0.55),
            ("Sun Protection Claims",      54, -0.18),
            ("Crusty After Sweat",         43, -0.51),
            ("Reflectivity",               32, -0.28),
        ],
        "quotes": [
            ("Buff",              "Breathing Through Fabric",   -0.78, "Original Buff over the mouth in winter and I'm gasping by mile 1. The fabric is too dense for actual exertion."),
            ("Naroo",             "Breathing Through Fabric",    0.55, "X5 has the breathable mouth panel actually working. Game changer for sub-zero runs without the gasping."),
            ("Smartwool",         "Drying Time",                 0.62, "Merino Buff dries fast and doesn't reek after a week of wear. The synthetic comparison is brutal."),
            ("Salomon",           "Slipping Off Face",          -0.55, "Bonatti Buff slides off my chin every 10 minutes. I gave up trying to use it as a face covering."),
            ("Buff",              "Multi-Use Reality vs Hype",  -0.68, "12 ways to wear it sticker is mostly fiction. I use 2 ways. Stop pretending it's a Swiss Army knife."),
            ("Outdoor Research",  "Glasses Fogging",            -0.71, "ActiveIce Buff over the nose fogs my prescription glasses instantly. Made me trip on a root last week."),
            ("Patagonia",         "Beard / Hair Catching",      -0.58, "Capilene Buff tugs my beard every time I pull it down. Small annoyance compounds over a 4-hour trail run."),
            ("Janji",             "Sun Protection Claims",       0.42, "Buff with UPF 50 actually held up on an exposed canyon run. Verified by my forearm tan line above and below."),
            ("Nathan",            "Crusty After Sweat",         -0.51, "ColdWeather Buff turns into cardboard after one ultra. Doesn't soften with washing."),
            ("Ciele",             "Reflectivity",                0.38, "TRBuff has small reflective stripe at the back. Small touch, useful at dusk."),
        ],
    },
}


def _trend(brand: str, base: float, drift: float) -> list:
    out = []
    today = datetime.now(timezone.utc).replace(day=1)
    rng = random.Random(hash(brand) & 0xFFFF)
    val = base
    for i in range(12):
        month = (today - timedelta(days=30 * (11 - i))).strftime("%Y-%m")
        val += drift + (rng.random() - 0.5) * 0.08
        val = max(-0.9, min(0.9, val))
        out.append({"month": month, "brand": brand, "avg_sentiment": round(val, 3),
                    "n": rng.randint(8, 35)})
    return out


# ---------------------------------------------------------------------------- #
# The combined / integrated view
# ---------------------------------------------------------------------------- #

def _build_brand_matrix(category: str, pain_points: list) -> list:
    rng = random.Random(category)
    out = []
    pain_categories = [p["category"] for p in pain_points]
    for brand in BRANDS:
        n_pains = rng.randint(3, 6)
        for pc in rng.sample(pain_categories, k=min(n_pains, len(pain_categories))):
            base_sent = next(p["avg_sentiment"] for p in pain_points if p["category"] == pc)
            out.append({
                "brand": brand,
                "pain_point": pc,
                "category": category,
                "count": rng.randint(8, 75),
                "avg_sentiment": round(base_sent + (rng.random() - 0.5) * 0.4, 3),
            })
    return out


def _build_quotes(category: str, profile: dict) -> list:
    rng = random.Random(category + "_q")
    out = []
    today = datetime.now(timezone.utc)
    for i, (brand, pp, sent, txt) in enumerate(profile["quotes"]):
        platform = ["reddit", "youtube", "trustpilot"][i % 3]
        permalink = {
            "reddit":     f"https://reddit.com/r/running/comments/example_{category}_{i}",
            "youtube":    f"https://www.youtube.com/watch?v=example_{category}_{i}",
            "trustpilot": f"https://www.trustpilot.com/review/{brand.lower().replace(' ', '')}.com#example_{i}",
        }[platform]
        out.append({
            "id": f"{platform}:{category}_{i}",
            "platform": platform,
            "category": category,
            "brand": brand,
            "pain_points": [pp],
            "sentiment": sent,
            "quote": txt,
            "permalink": permalink,
            "score": rng.randint(20, 320),
            "created_iso": (today - timedelta(days=rng.randint(2, 350))).isoformat(),
        })
    return out


def _opportunity_score(count: int, max_count: int, avg_sentiment: float,
                       brand_sentiment_spread: float) -> int:
    """0-100 score. High = many runners complain, deeply, with brand variance."""
    freq_norm = math.sqrt(count / max(1, max_count))
    negativity = max(0.0, -avg_sentiment)
    spread_factor = 1.0 + min(0.6, brand_sentiment_spread)
    raw = freq_norm * negativity * spread_factor
    return int(round(min(1.0, raw / 0.6) * 100))


def build_combined_payload() -> dict:
    today = datetime.now(timezone.utc).replace(microsecond=0)

    per_category = {}
    all_brand_matrix = []
    all_quotes = []
    pain_agg = defaultdict(lambda: {
        "count": 0,
        "weighted_sent_sum": 0.0,
        "by_category": defaultdict(int),
        "by_brand_sentiments": defaultdict(list),
    })

    for cat, profile in PROFILES.items():
        pain_points = [
            {"category": c, "count": cnt, "avg_sentiment": sent}
            for c, cnt, sent in profile["pain_points"]
        ]
        bm = _build_brand_matrix(cat, pain_points)
        quotes = _build_quotes(cat, profile)
        timeline = []
        rng = random.Random(cat + "_t")
        drift_table = {b: (rng.uniform(-0.05, 0.05), rng.uniform(-0.02, 0.02)) for b in BRANDS}
        for brand, (base, drift) in drift_table.items():
            timeline.extend(_trend(brand, base, drift))

        n_docs = sum(p["count"] for p in pain_points) // 2
        per_category[cat] = {
            "label": profile["label"],
            "n_docs": n_docs,
            "pain_points": pain_points,
            "brand_matrix": bm,
            "sentiment_timeline": timeline,
            "quotes": quotes,
        }
        all_brand_matrix.extend(bm)
        all_quotes.extend(quotes)

        for p in pain_points:
            agg = pain_agg[p["category"]]
            agg["count"] += p["count"]
            agg["weighted_sent_sum"] += p["avg_sentiment"] * p["count"]
            agg["by_category"][cat] += p["count"]
        for m in bm:
            pain_agg[m["pain_point"]]["by_brand_sentiments"][m["brand"]].append(m["avg_sentiment"])

    pains = []
    if pain_agg:
        max_count = max(a["count"] for a in pain_agg.values())
    else:
        max_count = 1
    for pain, agg in pain_agg.items():
        avg_sent = agg["weighted_sent_sum"] / max(1, agg["count"])
        brand_means = {b: mean(s) for b, s in agg["by_brand_sentiments"].items() if s}
        spread = pstdev(brand_means.values()) if len(brand_means) > 1 else 0.0
        worst = min(brand_means, key=brand_means.get) if brand_means else None
        best  = max(brand_means, key=brand_means.get) if brand_means else None
        score = _opportunity_score(agg["count"], max_count, avg_sent, spread)
        cat_breakdown = sorted(
            [{"category": c, "count": n} for c, n in agg["by_category"].items()],
            key=lambda x: -x["count"],
        )
        pains.append({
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
            "opportunity_score": score,
        })
    pains.sort(key=lambda p: -p["opportunity_score"])

    combined_tl = defaultdict(list)
    for cat_data in per_category.values():
        for t in cat_data["sentiment_timeline"]:
            combined_tl[(t["month"], t["brand"])].append((t["avg_sentiment"], t["n"]))
    combined_timeline = [
        {
            "month": m, "brand": b,
            "avg_sentiment": round(sum(s * n for s, n in scores) / max(1, sum(n for _, n in scores)), 3),
            "n": sum(n for _, n in scores),
        }
        for (m, b), scores in sorted(combined_tl.items())
    ]

    n_docs_total = sum(c["n_docs"] for c in per_category.values())
    return {
        "generated_at": today.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "n_docs_total": n_docs_total,
        "brands_tracked": BRANDS,
        "platforms": [
            {"platform": "reddit",     "count": int(n_docs_total * 0.65)},
            {"platform": "youtube",    "count": int(n_docs_total * 0.30)},
            {"platform": "trustpilot", "count": int(n_docs_total * 0.05)},
        ],
        "categories_meta": [
            {"key": "shoes",    "label": "Running Shoes",      "emoji": "👟", "color": "#56d364"},
            {"key": "tights",   "label": "Shorts & Tights",    "emoji": "🩳", "color": "#ff9b56"},
            {"key": "tee",      "label": "Short-sleeve Tees",  "emoji": "👕", "color": "#bc8cff"},
            {"key": "singlet",  "label": "Singlets & Tanks",   "emoji": "🎽", "color": "#58a6ff"},
            {"key": "socks",    "label": "Socks",              "emoji": "🧦", "color": "#ff7eb6"},
            {"key": "vest",     "label": "Vests & Hydration",  "emoji": "🦺", "color": "#ffd166"},
            {"key": "cap",      "label": "Caps & Hats",        "emoji": "🧢", "color": "#f0883e"},
            {"key": "headwear", "label": "Headwear & Buffs",   "emoji": "🪖", "color": "#06b6d4"},
        ],
        "top_needs": pains,
        "brand_matrix": all_brand_matrix,
        "sentiment_timeline": combined_timeline,
        "quotes": all_quotes,
        "per_category": per_category,
        "brand_growth": (_ig := build_brand_growth_payload()),
        "brand_growth_strava": (_sv := build_strava_payload()),
        "brand_growth_reddit": (_rd := build_reddit_mentions_payload()),
        "cross_validation": build_cross_validation(_ig, _sv, _rd),
    }


# ---------------------------------------------------------------------------- #
# HTML
# ---------------------------------------------------------------------------- #

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Runwear Insights — what runners need most</title>
<link rel="stylesheet" href="assets/dashboard.css" />
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.0/chart.umd.min.js"></script>
</head>
<body>

<header>
  <div>
    <h1>Runwear <span class="accent">Insights</span> <span style="font-weight:400;color:var(--muted);font-size:14px">· what runners need most right now</span></h1>
    <div class="meta" id="metaLine">Loading…</div>
  </div>
  <div class="controls">
    <label for="categoryFilter">Category:</label>
    <select id="categoryFilter">
      <option value="__all__">All apparel</option>
      <option value="shoes">👟 Running Shoes</option>
      <option value="tights">🩳 Shorts &amp; Tights</option>
      <option value="tee">👕 Short-sleeve Tees</option>
      <option value="singlet">🎽 Singlets &amp; Tanks</option>
      <option value="socks">🧦 Socks</option>
      <option value="vest">🦺 Vests &amp; Hydration</option>
      <option value="cap">🧢 Caps &amp; Hats</option>
      <option value="headwear">🪖 Headwear &amp; Buffs</option>
    </select>
    <label for="platformFilter">Source:</label>
    <select id="platformFilter"><option value="__all__">All sources</option></select>
    <label for="brandFilter">Brand:</label>
    <select id="brandFilter"><option value="__all__">All brands</option></select>
    <button id="resetBtn">Reset</button>
  </div>
</header>

<main>

  <section class="hero-card">
    <div class="hero-head">
      <h2>🎯 Top unmet needs across running apparel</h2>
      <p class="hero-sub">Ranked by opportunity score = how many runners complain × how angry they are × how much brand-by-brand variation. High score means there's a clear gap a brand can win.</p>
    </div>
    <div class="needs-grid" id="needsGrid"></div>
  </section>

  <section class="stats" id="statsRow"></section>

  <section class="grid">
    <article class="card grid-full">
      <h2>Pain-point frequency × sentiment</h2>
      <div class="sub">All product categories combined. Bar color = how negative; segment color = which category contributes (hover to see breakdown).</div>
      <div class="chart-wrap"><canvas id="painChart"></canvas></div>
    </article>

    <article class="card grid-full">
      <h2>Brand × pain-point matrix</h2>
      <div class="sub">Cell color = avg sentiment (red = users complain, green = users praise). Number = mention count. Click any cell to drill into quotes.</div>
      <div class="matrix" id="matrix"></div>
      <div class="legend">
        <span><span class="swatch" style="background:#f85149"></span>Strongly negative</span>
        <span><span class="swatch" style="background:#d29922"></span>Mixed / neutral</span>
        <span><span class="swatch" style="background:#2ea043"></span>Strongly positive</span>
      </div>
    </article>

    <article class="card grid-full">
      <h2>Sentiment trend by brand · last 12 months</h2>
      <div class="sub">Combined across all running apparel. Line up = users getting happier; line down = backlash building.</div>
      <div class="chart-wrap"><canvas id="trendChart"></canvas></div>
    </article>

    <article class="card grid-full">
      <h2>📈 Audience growth · silent preference shift</h2>
      <div class="sub">Reddit captures functional pain. Instagram follower growth captures aesthetic / identity pain. Boutique brands grow 5–10× faster than incumbents from a smaller base — that's the design gap incumbents haven't filled.</div>
      <div class="growth-grid">
        <div>
          <h3 style="font-size:13px;margin:0 0 10px;color:var(--muted);font-weight:500">Year-over-year follower growth</h3>
          <div class="chart-wrap" style="height:340px"><canvas id="growthBarChart"></canvas></div>
        </div>
        <div>
          <h3 style="font-size:13px;margin:0 0 10px;color:var(--muted);font-weight:500">Follower history (log scale)</h3>
          <div class="chart-wrap" style="height:340px"><canvas id="growthLineChart"></canvas></div>
        </div>
      </div>
      <div class="growth-summary" id="growthSummary"></div>
      <div class="growth-table" id="growthTable"></div>
    </article>

        <article class="card grid-full">
      <h2>📊 Cross-source validation · is the IG growth real?</h2>
      <div class="sub">Three independent signals: IG follower growth (passive aspiration), Strava club activity (actual use), Reddit mentions (organic word-of-mouth). Brands aligned across all three = real momentum. IG-only growth = likely paid pump.</div>
      <div class="xval-headline" id="xvalHeadline"></div>
      <div class="xval-table" id="xvalTable"></div>
      <div class="growth-grid" style="margin-top:18px">
        <div>
          <h3 style="font-size:13px;margin:0 0 10px;color:var(--muted);font-weight:500">Strava club weekly activities (real-use signal)</h3>
          <div class="chart-wrap" style="height:300px"><canvas id="stravaLineChart"></canvas></div>
        </div>
        <div>
          <h3 style="font-size:13px;margin:0 0 10px;color:var(--muted);font-weight:500">Reddit mentions / month (organic discussion)</h3>
          <div class="chart-wrap" style="height:300px"><canvas id="redditMentionsChart"></canvas></div>
        </div>
      </div>
    </article>

<article class="card grid-full">
      <h2>Representative quotes <span id="quoteFilterLabel" style="color:var(--muted);font-weight:400;font-size:12px;margin-left:8px"></span></h2>
      <div class="sub">Highest-signal posts. Click a card to open the original Reddit / YouTube / Trustpilot source.</div>
      <div class="quotes" id="quotes"></div>
    </article>
  </section>

</main>

<footer style="text-align:center;padding:36px 16px 60px;color:var(--muted);font-size:12px">
  Demo built on synthetic data. Run <code>python -m src.main</code> to populate with real Reddit + YouTube discussions.
  <a href="https://github.com/oruun/runwear-insights" style="color:var(--accent)">Repository</a> ·
  <a href="docs/Runwear_Insights_Design.docx" style="color:var(--accent)">Design doc</a>
</footer>

<script>
  window.RW_FALLBACK_DATA = {fallback_json};
</script>
<script src="assets/dashboard.js"></script>

</body>
</html>
"""




# ---------------------------------------------------------------------------- #
# Brand-growth signal (parallel to text scraping)
# ---------------------------------------------------------------------------- #

def build_brand_growth_payload() -> dict:
    """Run the IG growth signal source and shape it for the dashboard."""
    src = MockGrowthSource()
    scraper = InstagramGrowthScraper(src, BOUTIQUE_BRANDS + INCUMBENT_BRANDS)
    snapshots = scraper.collect()
    boutiques = [s for s in snapshots if s.tier == "boutique"]
    incumbents = [s for s in snapshots if s.tier == "incumbent"]
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    return {
        "captured_iso": snapshots[0].captured_iso if snapshots else "",
        "source_backend": "mock",
        "brands": [s.__dict__ for s in snapshots],
        "summary": {
            "boutique_avg_yoy": round(avg([s.growth_yoy for s in boutiques]), 4),
            "incumbent_avg_yoy": round(avg([s.growth_yoy for s in incumbents]), 4),
            "boutique_avg_engagement": round(avg([s.engagement_rate for s in boutiques]), 4),
            "incumbent_avg_engagement": round(avg([s.engagement_rate for s in incumbents]), 4),
            "growth_ratio": round(
                avg([s.growth_yoy for s in boutiques]) /
                max(0.001, avg([s.growth_yoy for s in incumbents])), 1,
            ),
        },
    }



# ---------------------------------------------------------------------------- #
# Cross-source signal payloads (Strava + Reddit mentions + IG)
# ---------------------------------------------------------------------------- #

def build_strava_payload() -> dict:
    src = MockStravaSource()
    snaps = StravaActivityScraper(src, BOUTIQUE_CLUBS + INCUMBENT_CLUBS).collect()
    return {
        "captured_iso": snaps[0].captured_iso if snaps else "",
        "source_backend": "mock",
        "clubs": [s.__dict__ for s in snaps],
    }


def build_reddit_mentions_payload() -> dict:
    from src.signals.reddit_mentions import _BASELINE_MENTIONS
    src = MockRedditMentionSource()
    snaps = RedditMentionScraper(src, list(_BASELINE_MENTIONS.keys())).collect()
    return {
        "captured_iso": snaps[0].captured_iso if snaps else "",
        "source_backend": "mock",
        "brands": [s.__dict__ for s in snaps],
    }


def build_cross_validation(ig_payload, strava_payload, reddit_payload) -> dict:
    """Triangulate the three growth signals per brand to flag authenticity."""
    ig_by_brand     = {b["brand"]: b for b in ig_payload.get("brands", [])}
    strava_by_brand = {c["brand"]: c for c in strava_payload.get("clubs", [])}
    reddit_by_brand = {b["brand"]: b for b in reddit_payload.get("brands", [])}

    rows = []
    for brand in ig_by_brand.keys():
        ig  = ig_by_brand.get(brand, {})
        sv  = strava_by_brand.get(brand, {})
        rd  = reddit_by_brand.get(brand, {})

        ig_yoy     = ig.get("growth_yoy", 0.0)
        strava_yoy = sv.get("growth_yoy", 0.0)
        reddit_yoy = rd.get("growth_yoy", 0.0)

        # Classification thresholds tuned to make the demo legible.
        high = lambda x: x > 0.40   # +40% YoY
        med  = lambda x: x > 0.20

        n_high = sum([high(ig_yoy), high(strava_yoy), high(reddit_yoy)])
        n_med  = sum([med(ig_yoy),  med(strava_yoy),  med(reddit_yoy)])

        if n_high == 3:
            cls, badge, note = "authentic", "🚀 Authentic", "All three signals strong — real organic momentum"
        elif n_high >= 2:
            cls, badge, note = "rising", "📈 Rising", "Two of three signals strong — momentum building"
        elif high(ig_yoy) and not med(strava_yoy) and not med(reddit_yoy):
            cls, badge, note = "hype", "⚠️ IG-only hype", "IG growing alone — may be paid promo"
        elif high(strava_yoy) and not med(ig_yoy):
            cls, badge, note = "cult", "🎯 Cult niche", "Real users, low broader awareness"
        elif n_med >= 2:
            cls, badge, note = "mature", "📊 Mature", "Established, growing steadily"
        elif n_med == 1:
            cls, badge, note = "mixed", "🔀 Mixed", "Inconsistent across sources"
        else:
            cls, badge, note = "saturated", "🐢 Saturated", "Big base, slow on every channel"

        rows.append({
            "brand": brand,
            "tier": ig.get("tier", "boutique"),
            "ig_yoy": ig_yoy,
            "strava_yoy": strava_yoy,
            "reddit_yoy": reddit_yoy,
            "ig_followers": ig.get("followers", 0),
            "strava_members": sv.get("members", 0),
            "reddit_mentions_per_month": rd.get("monthly_history", [{}])[-1].get("count", 0) if rd else 0,
            "classification": cls,
            "badge": badge,
            "note": note,
        })

    rows.sort(key=lambda r: -((r["ig_yoy"] + r["strava_yoy"] + r["reddit_yoy"]) / 3))
    return {"per_brand": rows}

def main():
    payload = build_combined_payload()
    with (ROOT / "data.json").open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    html = PAGE.replace("{fallback_json}", json.dumps(payload, ensure_ascii=False))
    (ROOT / "index.html").write_text(html, encoding="utf-8")

    print(f"  + index.html (single integrated page)")
    print(f"  + data.json ({payload['n_docs_total']} docs across "
          f"{len(payload['categories_meta'])} categories)")
    print(f"  Top need: {payload['top_needs'][0]['pain_point']} "
          f"(score {payload['top_needs'][0]['opportunity_score']})")


if __name__ == "__main__":
    main()
