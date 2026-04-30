"""
Central configuration. Edit here to tweak scope without touching code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List

from dotenv import load_dotenv

load_dotenv()


# ----------------------------- Platforms ---------------------------------- #
PLATFORMS: List[str] = ["reddit", "youtube"]   # "trustpilot" is a stub

# ----------------------------- Subreddits --------------------------------- #
SUBREDDITS: List[str] = [
    "running", "RunningShoeGeeks", "AdvancedRunning",
    "Marathon_Training", "trailrunning", "Ultramarathon",
    "femalerunners", "XXRunning",
]

# ------------------------------ Brands ------------------------------------ #
# Expanded in v0.4 to cover shoe/sock/vest/headwear specialists alongside
# the apparel-focused incumbents. Add an "insurgents" tier later.
BRANDS: List[str] = [
    # Mass-market athletic
    "Nike", "Adidas", "Under Armour", "Puma",
    # Running-specialist majors (essential for shoe coverage)
    "Hoka", "Asics", "Saucony", "Brooks", "New Balance", "Mizuno", "On",
    # Premium / boutique apparel
    "Tracksmith", "Janji", "Bandit", "Path Projects", "Ciele",
    # Outdoor / lifestyle that also makes running gear
    "Patagonia", "Lululemon", "Outdoor Research",
    # Hydration & vest specialists
    "Salomon", "Ultimate Direction", "Nathan", "CamelBak",
    # Sock specialists
    "Smartwool", "Injinji", "Balega", "Darn Tough", "Feetures",
    "Stance", "Bombas", "Swiftwick",
    # Headwear specialists
    "Buff", "Naroo", "Headsweats", "Boco",
]

# ------------------------------ Keywords ---------------------------------- #
# Used by the scraper to filter posts that actually mention a product.
# Must be broad enough to capture all 8 categories.
PRODUCT_KEYWORDS: List[str] = [
    # bottoms
    "shorts", "tights", "leggings", "pants", "half-tights",
    # tops
    "tee", "t-shirt", "shirt", "singlet", "tank",
    "jacket", "windbreaker",
    # shoes (NEW v0.4)
    "shoes", "shoe", "trainers", "supershoe", "carbon plate",
    "vaporfly", "alphafly", "metaspeed", "endorphin", "pegasus",
    "clifton", "bondi", "speedgoat", "cloudboom",
    # socks
    "socks", "sock",
    # vests & hydration (NEW v0.4)
    "vest", "hydration vest", "hydration pack", "soft flask",
    # caps (NEW v0.4)
    "cap", "running hat", "visor",
    # headwear (NEW v0.4)
    "buff", "neck gaiter", "balaclava", "headband",
    # other apparel
    "bra", "sports bra",
    "kit", "apparel", "gear",
]

# Pain-point taxonomy used by the local NLP analyzer + as guidance for the LLM.
PAIN_POINT_TAXONOMY = {
    "Chafing": ["chafe", "chafing", "rash", "raw"],
    "Fit & Sizing": ["sizing", "size up", "size down", "too tight", "too loose", "fits weird", "true to size", "boxy"],
    "Pockets": ["pocket", "no pocket", "phone pocket", "key pocket", "fell out"],
    "Ride-up / Slip-down": ["ride up", "rides up", "slip down", "slipping", "fall down"],
    "Breathability": ["sweaty", "doesn't breathe", "not breathable", "swampy", "stifling"],
    "Durability": ["pilling", "pill", "tear", "ripped", "fell apart", "after 10 washes", "hole"],
    "Odor Retention": ["stinks", "stinky", "smell", "odor", "funk"],
    "Price / Value": ["overpriced", "not worth", "too expensive", "value", "for the price"],
    "Waistband": ["waistband", "drawcord", "drawstring", "rolls down"],
    "Visibility / Reflectivity": ["reflective", "visibility", "be seen", "night run"],
    "Weather Performance": ["soaked", "wet", "cold weather", "winter", "rain"],
    "Compression": ["compression", "squeeze", "support"],
    "Seams / Stitching": ["seam", "stitch", "rubbed"],
    "Transparency / See-through": ["see through", "see-through", "sheer", "showing"],
    # Shoe-specific
    "Foam Durability": ["foam dies", "foam dead", "compressed", "lost bounce", "deadened"],
    "Outsole Wear": ["outsole gone", "outsole worn", "rubber gone", "tread gone"],
    "Heel Lockdown": ["heel slip", "heel slipping", "runner's loop", "heel lockdown"],
    # Sock-specific
    "Toe Blistering": ["to