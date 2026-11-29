"""Regions: which RioCan region a city or news item belongs to, and how much it matters.

Weights = % of RioCan's fair value by region, RioCan Supplemental Information Q3 2026, p. 2.
Region boundaries follow RioCan's footnotes where given (GTA: north to Newmarket, west to
Hamilton, east to Oshawa; Ottawa: Nepean/Vanier to Gatineau; Vancouver: east to Abbotsford).
Edmonton/Calgary/Montreal suburbs are our own assumption (metro area).
"""
import json
import os
import re
from functools import lru_cache

from config import SAMPLE_DIR

REGION_WEIGHT = {  # % of fair value, Q3 2026
    "GTA": 57.6, "Calgary": 12.1, "Ottawa": 12.0, "Edmonton": 5.0,
    "Vancouver": 4.9, "Montreal": 2.7, "Others": 5.7, "National": None,
}

CITY_TO_REGION = {
    # GTA
    "toronto": "GTA", "scarborough": "GTA", "north york": "GTA", "etobicoke": "GTA",
    "mississauga": "GTA", "brampton": "GTA", "vaughan": "GTA", "thornhill": "GTA",
    "richmond hill": "GTA", "markham": "GTA", "newmarket": "GTA", "east gwillimbury": "GTA",
    "ajax": "GTA", "pickering": "GTA", "whitby": "GTA", "oshawa": "GTA", "oakville": "GTA",
    "burlington": "GTA", "milton": "GTA", "halton hills": "GTA", "hamilton": "GTA",
    # Ottawa
    "ottawa": "Ottawa", "gatineau": "Ottawa", "kanata": "Ottawa", "nepean": "Ottawa", "orleans": "Ottawa",
    # Calgary
    "calgary": "Calgary",
    # Edmonton
    "edmonton": "Edmonton", "st. albert": "Edmonton", "sherwood park": "Edmonton",
    # Vancouver
    "vancouver": "Vancouver", "surrey": "Vancouver", "langley": "Vancouver", "abbotsford": "Vancouver",
    "burnaby": "Vancouver", "richmond, b.c.": "Vancouver",
    # Montreal
    "montreal": "Montreal", "montréal": "Montreal", "laval": "Montreal", "kirkland": "Montreal",
    "longueil": "Montreal", "longueuil": "Montreal", "sainte-thérèse": "Montreal", "rosemere": "Montreal",
    "sainte-julie": "Montreal", "vaudreuil-dorion": "Montreal", "saint-jean-sur-richelieu": "Montreal",
}


def region_of_city(city):
    return CITY_TO_REGION.get((city or "").strip().lower(), "Others")


@lru_cache(maxsize=1)
def properties():
    """RioCan's 159 properties (from RioCan's leasing website) as dicts, each with its region."""
    with open(os.path.join(SAMPLE_DIR, "properties.json"), encoding="utf-8") as f:
        d = json.load(f)
    rows = [dict(zip(d["columns"], r)) for r in d["rows"]]
    for p in rows:
        p["region"] = region_of_city(p["city"])
    return rows


@lru_cache(maxsize=1)
def aif_properties():
    """RioCan's property schedule from its 2026 AIF: name, city, ownership, NLA, major tenants, % leased
    (sample_data/aif_properties.json, built by parse_aif.py). Empty list if missing."""
    path = os.path.join(SAMPLE_DIR, "aif_properties.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)["properties"]


def property_count(region):
    return sum(1 for p in properties() if p["region"] == region)


# Words that identify a region in news text (city names first, longest first so "North York" beats "York")
_KEYWORDS = sorted(CITY_TO_REGION.items(), key=lambda kv: -len(kv[0])) + [
    ("gta", "GTA"), ("greater toronto", "GTA"), ("york region", "GTA"), ("durham region", "GTA"),
    ("peel region", "GTA"), ("halton", "GTA"),
]


def detect_region(text):
    """Best-guess region from text; 'National' if no place is named."""
    t = " " + (text or "").lower() + " "
    for word, region in _KEYWORDS:
        if re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", t):
            return region
    return "National"


# Canadian places where RioCan has NO property (used to stop "affects RioCan" for e.g. a store in Halifax)
NON_RIOCAN_PLACES = [
    "halifax", "dartmouth", "nova scotia", "saint john", "moncton", "new brunswick", "st. john's",
    "newfoundland", "charlottetown", "prince edward island", "p.e.i.", "quebec city", "sherbrooke",
    "trois-rivières", "saguenay", "winnipeg", "manitoba", "saskatoon", "regina", "saskatchewan",
    "lethbridge", "red deer", "medicine hat", "grande prairie", "victoria, b.c.", "kelowna", "kamloops",
    "nanaimo", "prince george", "windsor, ont", "london, ont", "kitchener", "waterloo", "guelph",
    "thunder bay", "sault ste. marie", "peterborough", "belleville", "whitehorse", "yellowknife", "iqaluit",
]
RIOCAN_PROVINCES = ["ontario", "alberta", "british columbia", "b.c.", "quebec", "québec"]


def _named(word, t):
    return re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", t) is not None


def places_outside_riocan(text):
    """Places named in the text where RioCan has no property, but only if NO RioCan city or province
    is named too. [] = no such place, or the text also names a RioCan market."""
    t = " " + (text or "").lower() + " "
    riocan = set(CITY_TO_REGION) | {p["city"].lower() for p in properties()} | set(RIOCAN_PROVINCES)
    if any(_named(w, t) for w in riocan):
        return []
    return [w.title() for w in NON_RIOCAN_PLACES if _named(w, t)]


def region_label(region):
    w = REGION_WEIGHT.get(region)
    if w is None:
        return f"{region} (no single region)"
    return f"{region} ({w}% of RioCan fair value, {property_count(region)} properties)"
