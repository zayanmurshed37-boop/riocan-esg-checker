"""Builds sample_data/aif_properties.json from RioCan's 2026 Annual Information Form (property schedule, pp. 42-51):
every property with city, ownership, NLA, major tenants and % leased, linked to coordinates from the leasing website.
Run once:  python parse_aif.py
"""
import json
import os
import re

from pypdf import PdfReader

AIF = os.path.join("data", "docs", "Q4-2025-AIF-Final.pdf")
CITY = re.compile(r"^(.+?), (AB|BC|NB|ON|PQ|QC|NS|SK|MB)\b(.*)$")
NAME_LINE = re.compile(r"^[A-Z0-9][A-Z0-9 &'’\.\-\(\)/,+É]*$")
ROW = re.compile(r"^\s*(\d+) %\s+([\d,]+)\s+([\d,]+)\s*(.*?)\s*(\d+\.\d)\s*%", re.S)


JUNK = re.compile(r"Property Name|Ownership|^Interest|NLA|Sqft|Major Tenants|Percent|Leased|^\d+$|^(Alberta|British Columbia|"
                  r"New Brunswick|Ontario|Quebec|Nova Scotia|Saskatchewan|Manitoba)\s*$|^Notes|^\d\.|following information")


def _name(buffer):
    """The property name = the last name-like lines before the 'City, PR' line."""
    out = []
    for line in reversed(buffer):
        if not line or JUNK.search(line) or line.endswith(".") or len(line) > 45 or ":" in line:
            break
        out.insert(0, line)
        if len(out) == 4:
            break
    return " ".join(" ".join(out).split())


def parse(path=AIF):
    reader = PdfReader(path)
    pages = [reader.pages[i].extract_text() or "" for i in range(len(reader.pages))]
    start = max(i for i, t in enumerate(pages) if "Property Specific Information" in t)
    lines = [l.strip() for t in pages[start:start + 12] for l in t.split("\n")]
    props, buffer, i = [], [], 0
    while i < len(lines):
        m = CITY.match(lines[i])
        if m:
            rest, j = m.group(3), i + 1
            while not re.search(r"\d+\.\d\s*%", rest) and j < len(lines) and j < i + 12:
                rest += " " + lines[j]
                j += 1
            r = ROW.match(rest)
            name = _name(buffer)
            if r and name:
                tenants = [t.strip().rstrip("*").strip() for t in re.split(r",|/", r.group(4)) if t.strip()]
                name = re.split(r"\d+\.\d\s*%", name)[-1].strip()  # a record glued to the next name
                nice = name.title().replace("Riocan", "RioCan").replace("'S", "'s").replace("’S", "’s")
                nice = re.sub(r"(\d)(St|Nd|Rd|Th)\b", lambda x: x.group(1) + x.group(2).lower(), nice)
                props.append({"name": nice, "city": m.group(1).strip(), "province": m.group(2),
                              "ownership_pct": int(r.group(1)), "nla_riocan_sqft": int(r.group(2).replace(",", "")),
                              "nla_site_sqft": int(r.group(3).replace(",", "")), "major_tenants": tenants,
                              "pct_leased": float(r.group(5))})
                i, buffer = j, []
                continue
        buffer.append(lines[i])
        i += 1
    return props


def link_coordinates(props):
    from regions import properties
    site = properties()
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower().replace("riocan", "").replace("shopping centre", ""))  # noqa: E731
    by = {norm(p["name"]): p for p in site}
    for p in props:
        hit = by.get(norm(p["name"]))
        if not hit:  # same city and a name contained in the other
            hit = next((s for s in site if s["city"].lower()[:5] == p["city"].lower()[:5]
                        and (norm(p["name"]) in norm(s["name"]) or norm(s["name"]) in norm(p["name"]))
                        and len(norm(s["name"])) > 4), None)
        p["lat"], p["lng"] = (hit["lat"], hit["lng"]) if hit else (None, None)
        p["leasing_site_name"] = hit["name"] if hit else None
    return props


if __name__ == "__main__":
    props = link_coordinates(parse())
    out = {"source": "RioCan 2026 Annual Information Form (as at December 31, 2025), property schedule pp. 42-51",
           "note": "Major tenants as listed by RioCan (* = non-owned anchor next to the property). Coordinates from "
                   "RioCan's leasing website where the property names match.",
           "properties": props}
    with open(os.path.join("sample_data", "aif_properties.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(f"{len(props)} properties parsed; {sum(1 for p in props if p['lat'])} linked to coordinates.")
