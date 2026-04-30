"""
Map a free-text doc to one (or more) of eight running-apparel categories:

  shoes    — running shoes (跑鞋)
  tights   — bottoms: shorts / tights / leggings / pants (跑裤、短裤)
  tee      — short-sleeved tops (短袖)
  singlet  — sleeveless tops (背心)
  socks    — running socks (袜)
  vest     — running / hydration vests (马甲、水袋背心)
  cap      — caps and hats (跑帽)
  headwear — buffs / neck gaiters / balaclavas / headbands (头套、围脖)

A doc may match multiple categories; each is recorded so a doc about a
shoe-and-sock combo lands in both dashboards. Primary category = the one
with the most keyword hits (ties broken by CATEGORY_ORDER below).
"""
from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List, Tuple

# Keys are dashboard slugs / URL fragments / CSS class names.
CATEGORY_LEXICON: Dict[str, List[str]] = {
    "shoes": [
        "running shoes", "running shoe", "trail shoes", "trail shoe",
        "race shoes", "race shoe", "training shoes", "training shoe",
        "supershoe", "super-shoe", "super shoe", "carbon plate", "carbon-plated",
        "daily trainer", "racing flat", "tempo shoe", "speedwork shoe",
        "trainers ", "sneakers ",
        # popular model names — high-precision signal
        "vaporfly", "alphafly", "metaspeed", "endorphin pro", "endorphin speed",
        "pegasus", "vomero", "novablast", "magic speed", "superblast",
        "clifton", "bondi", "rincon", "speedgoat", "mach x", "mach 6",
        "ghost", "adrenaline", "hyperion",
        "cloudboom", "cloudmonster", "cloudsurfer",
        "fuelcell", "rebel", "more v", "supercomp",
        "deviate nitro", "wave rebellion",
        # Chinese
        "跑鞋", "运动鞋", "竞速鞋", "训练鞋",
    ],
    "tights": [
        "tights", "leggings", "running pants", "track pants",
        "running shorts", "shorts", "half-tights", "half tights",
        "compression shorts", "compression tights", "split shorts",
        "lined shorts", "two-in-one", "2-in-1",
        "跑裤", "短裤", "紧身裤", "压缩裤",
    ],
    "tee": [
        "tee", "t-shirt", "tshirt",
        "short sleeve", "short-sleeve", "short sleeved",
        "running shirt", "training shirt", "performance shirt",
        "short sleeve top", "ss top", "ss tee",
        "短袖", "短袖t",
    ],
    "singlet": [
        "singlet", "tank top", "tank ", " tank,", " tank.",
        "sleeveless", "racing top", "race singlet",
        # NB: avoid "vest top" here in v0.4 since "vest" is now its own
        # category. Singlets are still well-covered by the above.
        "背心",
    ],
    "socks": [
        "running socks", "running sock", "compression sock", "compression socks",
        "no-show sock", "no-show socks", "ankle sock", "ankle socks",
        "crew sock", "crew socks", "toe sock", "toe socks", "five-finger sock",
        "anti-blister sock", "merino sock", "merino socks",
     