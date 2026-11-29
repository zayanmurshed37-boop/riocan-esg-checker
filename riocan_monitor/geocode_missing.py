"""Fill in coordinates for AIF properties that could not be linked to RioCan's leasing website (Minimum Expectations
#3: every property with an address and coordinates). Uses OpenStreetMap's Nominatim geocoder, one request every
POLITE_SECONDS (default 3 s), and writes the result back to sample_data/aif_properties.json.

Run:  python geocode_missing.py   (or double-click geocode.bat). Properties already with coordinates are skipped.
"""
import json
import os
import re
import time

import requests

from config import POLITE_SECONDS, SAMPLE_DIR

PATH = os.path.join(SAMPLE_DIR, "aif_properties.json")
URL = "https://nominatim.openstreetmap.org/search"
HEADERS = {"User-Agent": "MGOC50-RioCan-project (UTSC student project)"}
PROV = {"PQ": "QC"}


def queries(p):
    name = re.sub(r"\s*\((Residential|Retail)\)", "", p["name"]).replace("Abbottsford", "Abbotsford")
    city = p["city"].replace("Abbottsford", "Abbotsford")
    prov = PROV.get(p["province"], p["province"])
    yield f"{name}, {city}, {prov}, Canada"
    if not re.match(r"\d", name):  # a centre's name: try it as a shopping centre, then RioCan + name
        yield f"{name} shopping centre, {city}, {prov}, Canada"
        yield f"RioCan {name}, {city}, Canada"


def main():
    with open(PATH, encoding="utf-8") as f:
        data = json.load(f)
    todo = [p for p in data["properties"] if not p.get("lat")]
    print(f"{len(todo)} properties without coordinates")
    for p in todo:
        for q in queries(p):
            time.sleep(POLITE_SECONDS)
            r = requests.get(URL, params={"q": q, "format": "json", "limit": 1, "countrycodes": "ca"},
                             headers=HEADERS, timeout=30)
            hits = r.json() if r.ok else []
            if hits:
                p["lat"], p["lng"] = round(float(hits[0]["lat"]), 6), round(float(hits[0]["lon"]), 6)
                p["coord_source"] = f"OpenStreetMap Nominatim: '{q}'"
                print(f"OK    {p['name']} ({p['city']}): {p['lat']}, {p['lng']}  <- {q}")
                break
        else:  # last resort: the city's centre, clearly marked as approximate
            q = f"{p['city'].replace('Abbottsford', 'Abbotsford')}, {PROV.get(p['province'], p['province'])}, Canada"
            time.sleep(POLITE_SECONDS)
            r = requests.get(URL, params={"q": q, "format": "json", "limit": 1, "countrycodes": "ca"},
                             headers=HEADERS, timeout=30)
            hits = r.json() if r.ok else []
            if hits:
                p["lat"], p["lng"] = round(float(hits[0]["lat"]), 6), round(float(hits[0]["lon"]), 6)
                p["coord_source"] = "APPROXIMATE: city centre (property not found on OpenStreetMap)"
                print(f"APPROX {p['name']} ({p['city']}): city centre {p['lat']}, {p['lng']}")
            else:
                print(f"MISS  {p['name']} ({p['city']}): not found")
    data["note"] = data.get("note", "") + " Missing coordinates filled from OpenStreetMap Nominatim (geocode_missing.py)."
    with open(PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    have = sum(1 for p in data["properties"] if p.get("lat"))
    approx = sum(1 for p in data["properties"] if str(p.get("coord_source", "")).startswith("APPROX"))
    print(f"Saved. {have} of {len(data['properties'])} properties now have coordinates ({approx} approximate: city centre).")


if __name__ == "__main__":
    main()
