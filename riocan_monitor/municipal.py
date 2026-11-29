"""Municipal checker: recent building permits near RioCan properties.

Data: city open data portals (official, primary sources). No AI is needed: each permit is
matched to the nearest RioCan property and scored with a transparent rubric.
- Toronto: CKAN datastore (no coordinates) -> matched by same street + nearby street number
- Calgary, Edmonton: Socrata (latitude/longitude) -> matched by distance
"""
import json
import math
import re
import statistics
from datetime import date, timedelta
from functools import lru_cache

import requests

from regions import properties

HEADERS = {"User-Agent": "Mozilla/5.0 (RioCan student monitoring project)"}

PERMIT_RULES = [  # building permits are scored by code (no AI): RioCan's 0-3 scale
    "3 - a big project (cost $5M+, 50+ homes, or new commercial space) within about 250 m, "
    "or major work (new building, addition, demolition) at the RioCan property itself",
    "2 - major work within about 250 m, a big project within about 1 km, a fire near the property, "
    "or a fit-out for a new tenant at the property itself",
    "1 - major work within about 1 km (background on the trade area)",
    "0 - routine work (interior repairs, HVAC, plumbing, signs, locks) or more than 1 km away: not saved",
]

STREET_TYPES = {"AVENUE", "AVE", "STREET", "ST", "ROAD", "RD", "BOULEVARD", "BLVD", "DRIVE", "DR", "CRESCENT",
                "CRES", "WAY", "LANE", "LN", "PARKWAY", "PKWY", "TRAIL", "TR", "PLACE", "PL", "COURT", "CRT",
                "GATE", "LINE", "CIRCLE", "TERRACE", "SQUARE", "SQ", "HIGHWAY", "HWY", "BYPASS"}
DIRECTIONS = {"W", "E", "N", "S", "WEST", "EAST", "NORTH", "SOUTH", "NW", "NE", "SW", "SE"}


# ---------- helpers ----------
def norm_street(name):
    words = re.sub(r"[^A-Z0-9 ]", " ", (name or "").upper()).split()
    while words and (words[-1] in STREET_TYPES or words[-1] in DIRECTIONS):
        words.pop()
    return " ".join(words)


def street_direction(name):
    """'Queen Street West' -> 'W'; '' if no east/west given (Toronto numbers restart at Yonge St)."""
    words = re.sub(r"[^A-Z0-9 ]", " ", (name or "").upper()).split()
    for w in reversed(words[-3:]):
        if w in ("W", "WEST"):
            return "W"
        if w in ("E", "EAST"):
            return "E"
    return ""


def parse_address(addr):
    """'2061-2215 Steeles Avenue West and 81 ...' -> (2061, 'STEELES')."""
    first = re.split(r",| and | & ", addr or "")[0].strip()
    m = re.match(r"^(\d+)[A-Za-z]?\s*(?:-\s*\d+)?\s+(.+)$", first)
    if not m:
        return None, norm_street(first), street_direction(first)
    return int(m.group(1)), norm_street(m.group(2)), street_direction(m.group(2))


def distance_m(lat1, lng1, lat2, lng2):
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _num(x):
    try:
        return float(str(x).replace(",", "").replace("$", "").strip() or 0)
    except ValueError:
        return 0.0


# ---------- fetchers: each returns permits in one common shape ----------
def fetch_toronto(src, since):
    base, rid = src["url"], src["resource_id"]
    sql = (f'SELECT * FROM "{rid}" WHERE "ISSUED_DATE" >= \'{since}\' OR "APPLICATION_DATE" >= \'{since}\' '
           f'ORDER BY "APPLICATION_DATE" DESC LIMIT 20000')
    r = requests.get(f"{base}/api/3/action/datastore_search_sql", params={"sql": sql}, headers=HEADERS, timeout=90)
    if r.status_code != 200 or not r.json().get("success"):
        # Fallback: ask only for streets where RioCan has Toronto properties
        streets = sorted({parse_address(p["address"])[1] for p in properties()
                          if p["city"] in ("Toronto", "Scarborough")} - {""})
        r = requests.get(f"{base}/api/3/action/datastore_search", headers=HEADERS, timeout=90, params={
            "resource_id": rid, "limit": 20000, "sort": "APPLICATION_DATE desc",
            "filters": __import__("json").dumps({"STREET_NAME": streets})})
        r.raise_for_status()
    out = []
    for rec in r.json()["result"]["records"]:
        issued, applied = (rec.get("ISSUED_DATE") or "")[:10], (rec.get("APPLICATION_DATE") or "")[:10]
        if max(issued, applied) < since:
            continue
        street = " ".join(x for x in [rec.get("STREET_NAME"), rec.get("STREET_TYPE"), rec.get("STREET_DIRECTION")] if x)
        num = re.match(r"\d+", str(rec.get("STREET_NUM") or ""))
        out.append({
            "permit_id": f"TOR-{rec.get('PERMIT_NUM')}-{rec.get('REVISION_NUM')}",
            "address": f"{rec.get('STREET_NUM', '')} {street}".strip(),
            "street_num": int(num.group()) if num else None, "street": norm_street(rec.get("STREET_NAME")),
            "direction": street_direction(rec.get("STREET_DIRECTION") or ""),
            "issued": issued, "applied": applied, "status": rec.get("STATUS") or "",
            "type": rec.get("PERMIT_TYPE") or "", "work": rec.get("WORK") or "",
            "description": rec.get("DESCRIPTION") or "", "cost": _num(rec.get("EST_CONST_COST")),
            "units": int(_num(rec.get("DWELLING_UNITS_CREATED"))),
            "commercial": bool(_num(rec.get("MERCANTILE"))) or "retail" in (rec.get("PROPOSED_USE") or "").lower(),
            "lat": None, "lng": None, "city": "Toronto",
        })
    return out


SOCRATA_FIELDS = {  # our name -> each city's field name
    "calgary": {"date": "issueddate", "applied": "applieddate", "id": "permitnum", "address": "originaladdress",
                "type": "permitclassgroup", "work": "workclassgroup", "description": "description",
                "cost": "estprojectcost", "units": "housingunits", "status": "statuscurrent",
                "lat": "latitude", "lng": "longitude"},
    "edmonton": {"date": "issue_date", "applied": "permit_date", "id": "row_id", "address": "address",
                 "type": "job_category", "work": "work_type", "description": "job_description",
                 "cost": "construction_value", "units": "units_added", "status": "job_category",
                 "lat": "latitude", "lng": "longitude"},
}


def fetch_socrata(src, since):
    f = SOCRATA_FIELDS[src["city"]]
    r = requests.get(src["url"], headers=HEADERS, timeout=90, params={
        "$where": f"{f['date']} >= '{since}T00:00:00'", "$order": f"{f['date']} DESC", "$limit": 20000})
    r.raise_for_status()
    out = []
    for rec in r.json():
        g = lambda k: rec.get(f[k])  # noqa: E731
        text = f"{g('type')} {g('description')}".lower()
        out.append({
            "permit_id": f"{src['city'][:3].upper()}-{g('id')}",
            "address": g("address") or "", "street_num": None, "street": "",
            "issued": (g("date") or "")[:10], "applied": (g("applied") or "")[:10], "status": g("status") or "",
            "type": g("type") or "", "work": g("work") or "", "description": g("description") or "",
            "cost": _num(g("cost")), "units": int(_num(g("units"))),
            "commercial": any(w in text for w in ("commercial", "retail", "mercantile", "store")),
            "lat": _num(g("lat")) or None, "lng": _num(g("lng")) or None, "city": src["city"].title(),
        })
    return out


# ---------- matching + scoring ----------
OLD_M_PER_NUMBER = 1.6  # used before Nov 25, 2026 (too small); kept only to re-score older saved permits


@lru_cache(maxsize=1)
def metres_per_number():
    """Toronto permits have no coordinates, so distance = street-number gap x metres per number.
    Calibrated on RioCan's own GTA properties: two properties on the same street with known coordinates give
    real metres per street number (e.g. Yonge ~2.5, Bloor W ~3.2, Eglinton E ~4-5).
    Returns ({(street, direction): m}, overall median)."""
    rows = []
    for p in properties():
        if p["region"] != "GTA" or not p.get("lat"):
            continue
        num, street, d = parse_address(p["address"])
        if num:
            rows.append((street, d or street_direction(p["name"]) or "", num, p["lat"], p["lng"]))
    per_street, all_ratios = {}, []
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a[0] == b[0] and a[1] == b[1] and abs(a[2] - b[2]) >= 100:
                r = distance_m(a[3], a[4], b[3], b[4]) / abs(a[2] - b[2])
                if 1.5 <= r <= 8:  # ignore pairs in different towns that share a street name
                    per_street.setdefault((a[0], a[1]), []).append(r)
                    all_ratios.append(r)
    return ({k: statistics.median(v) for k, v in per_street.items()},
            statistics.median(all_ratios) if all_ratios else 4.0)


def toronto_distance(street, direction, gap):
    table, default = metres_per_number()
    m = table.get((street, direction or "")) or default
    return gap * m, m


def nearest_property(permit):
    """Return (property, distance_m or None, how) for the closest RioCan property, or (None, None, '')."""
    city_props = [p for p in properties() if p["region"] in ("GTA", "Calgary", "Edmonton")]
    best = (None, None, "")
    if permit["lat"] and permit["lng"]:
        for p in city_props:
            if p.get("lat") and p.get("lng"):
                d = distance_m(permit["lat"], permit["lng"], p["lat"], p["lng"])
                if d <= 1000 and (best[1] is None or d < best[1]):
                    best = (p, d, f"{d:.0f} m away")
    elif permit["street"] and permit["street_num"]:
        for p in city_props:
            if p["city"] not in ("Toronto", "Scarborough"):
                continue
            num, street, direction = parse_address(p["address"])
            direction = direction or street_direction(p["name"])  # e.g. address "85 Bloor Street", name "...West"
            same_side = not direction or not permit.get("direction") or direction == permit["direction"]
            if street == permit["street"] and num and same_side:
                gap = abs(num - permit["street_num"])
                dist, m = toronto_distance(street, direction, gap)
                if dist <= 1000 and (best[1] is None or dist < best[1]):
                    best = (p, dist, f"on the same street, {gap} street numbers apart "
                                     f"(about {dist:.0f} m, estimated at {m:.1f} m per street number)")
    return best


ROUTINE = re.compile(r"\b(sign|signs|lock|locks|maglock|hvac|plumbing|mechanical|electrical|sprinkler|fire alarm|"
                     r"repair|re-?roof|roofing|balcony|deck|porch|shoring)\b", re.I)
MAJOR = re.compile(r"(?<!\w)(new building|new construction|construct (?:a )?new|(?<!interior )demolition|(?<!interior )demolish|addition\(s\)|"
                   r"new houses?|new (?:commercial|retail|mixed[- ]use|residential) building)(?!\w)", re.I)
FITOUT = re.compile(r"\bfit[- ]?(?:up|out)\b|\bnew (?:tenant|store|restaurant)\b", re.I)


def classify_work(work, description):
    """(major, fitout, fire) from the permit's work type and description, with whole-word matches
    (so 'additional locks' or 'in addition to' is not an addition)."""
    text = f"{work} {description}"
    # "Building Permit Related(MS/PS/DR/FS)" are mechanical, plumbing, drain and sprinkler sub-permits of a main permit
    sub = re.match(r"\s*(hvac|plumbing|drain|fs|sprinkler|electrical|mechanical)\b", description or "", re.I)
    routine = (bool(ROUTINE.search(work or "")) or "interior" in (work or "").lower()
               or "building permit related" in (work or "").lower() or bool(sub))
    major = bool(MAJOR.search(text)) and not routine
    fitout = bool(FITOUT.search(text)) and not sub and "building permit related" not in (work or "").lower()
    return major, fitout, bool(re.search(r"\bfire (?:damage|restoration|repair)|^fire damage", text, re.I))


def permit_score(major, big, dist, fire=False, fitout=False):
    """RioCan's 0-3 scale applied to a permit (see PERMIT_RULES)."""
    if dist is None or dist > 1000:
        return 0
    if (big and dist <= 250) or (major and dist < 30):
        return 3
    if (major and dist <= 250) or big or (fire and dist <= 250) or (fitout and dist < 30):
        return 2
    return 1 if major else 0


def score_permit(permit, dist):
    major, fitout, fire = classify_work(permit["work"] or permit["type"], permit["description"])
    big = permit["cost"] >= 5_000_000 or permit["units"] >= 50 or (permit["commercial"] and major)
    c = {
        "distance": {"met": dist is not None and dist <= 250,
                     "reason": f"About {dist:.0f} m from the property." if dist is not None else "No nearby property."},
        "major_work": {"met": major, "reason": f"Work type: {permit['work'] or permit['type'] or 'not stated'} "
                                               "(new building, addition or demolition counts; interior, signs, HVAC do not)."},
        "big_project": {"met": big, "reason": f"Estimated cost ${permit['cost']:,.0f}; new homes: {permit['units']}; "
                                              f"new commercial space: {'yes' if permit['commercial'] and major else 'no'}."},
        "new_tenant_fit_out": {"met": fitout and dist is not None and dist < 30,
                               "reason": "Fit-out for a new tenant at the RioCan property itself." if fitout else "No."},
        "fire": {"met": fire, "reason": "Fire damage." if fire else "No fire."},
    }
    return c, permit_score(major, big, dist, fire, fitout)


def analyse_permit(permit, prop, dist, how):
    criteria, pts = score_permit(permit, dist)
    adds_space = criteria["big_project"]["met"] or criteria["major_work"]["met"]
    effects = []
    if permit["units"] >= 50:
        effects.append(f"{permit['units']} new homes could add customers for the centre")
    if permit["commercial"] and adds_space:
        effects.append("new commercial space could bring competition or useful co-tenancy")
    if "demolition" in permit["description"].lower() or "demolition" in permit["work"].lower():
        effects.append("demolition/construction may disrupt access or parking")
    if dist is not None and dist < 30:
        effects.insert(0, "the permit is at the RioCan property itself (likely tenant or landlord work)")
    if not effects:
        effects.append("activity near the property; check whether it affects traffic, parking or neighbouring uses")
    return {
        "headline": f"{permit['work'] or permit['type']} permit near {prop['name']}",
        "summary": f"{permit['description'] or permit['type']} at {permit['address']} "
                   f"(status: {permit['status'] or 'n/a'}; est. cost ${permit['cost']:,.0f}).",
        "topic": "Development", "substantive": pts >= 2, "status": permit["status"] or "Permit",
        "why_it_matters": f"{permit['address']} is {how} RioCan's {prop['name']} ({prop['type'] or 'property'}, "
                          f"{prop['address']}). Possible effect: {'; '.join(effects)}.",
        "possible_gap": "None identified", "next_step": "Leasing/development team to review the permit details and site plan.",
        "criteria": criteria, "rubric": "permit", "relevance_score": pts, "scale": 3,
        "property": prop["name"], "distance_m": None if dist is None else round(dist),
    }


DEVAPP_TYPES = {"OZ": "Rezoning / Official Plan amendment", "SA": "Site plan application", "SB": "Plan of subdivision"}


def fetch_toronto_devapps(src, since):
    """Toronto development applications (rezoning, site plan, subdivision) submitted since `since` that are on the
    same street as a RioCan property and within about 1 km. Returns news-like items for the AI workflow."""
    from fetcher import polite_wait  # same politeness rule as the other sources
    polite_wait(src["url"])  # (the SQL endpoint is switched off for this dataset: newest 3000 rows, filtered here)
    r = requests.get(f"{src['url']}/api/3/action/datastore_search", headers=HEADERS, timeout=90, params={
        "resource_id": src["resource_id"], "limit": 3000, "sort": "DATE_SUBMITTED desc"})
    r.raise_for_status()
    apps = {}
    for rec in r.json()["result"]["records"]:
        if rec.get("APPLICATION_TYPE") not in DEVAPP_TYPES or (rec.get("DATE_SUBMITTED") or "")[:10] < since:
            continue
        apps.setdefault(rec["APPLICATION#"], []).append(rec)  # one application can list several addresses
    items = []
    for no, recs in apps.items():
        best = None
        for rec in recs:
            num = re.match(r"\d+", str(rec.get("STREET_NUM") or ""))
            p = {"street_num": int(num.group()) if num else None, "street": norm_street(rec.get("STREET_NAME")),
                 "direction": street_direction(rec.get("STREET_DIRECTION") or ""), "lat": None, "lng": None}
            prop, dist, how = nearest_property(p)
            if prop and (best is None or dist < best[1]):
                best = (prop, dist, how, rec)
        if not best:
            continue
        prop, dist, how, rec = best
        street = " ".join(x.strip() for x in [rec.get("STREET_NAME") or "", (rec.get("STREET_TYPE") or "").title(),
                                              rec.get("STREET_DIRECTION") or ""] if x and x.strip())
        addr = f"{rec.get('STREET_NUM', '')} {street.title()}".strip()
        kind = DEVAPP_TYPES[rec["APPLICATION_TYPE"]]
        day = (rec.get("DATE_SUBMITTED") or "")[:10]
        items.append({
            "title": f"{kind} {no} — {addr}", "date": day,
            "url": rec.get("APPLICATION_URL") or f"toronto-devapp-{no}",
            "snippet": f"City of Toronto development application {no} ({kind}), submitted {day}, status "
                       f"{rec.get('STATUS') or 'n/a'}, at {addr}. {rec.get('DESCRIPTION') or ''}"[:900],
            "facts": [f"Nearest RioCan property: {prop['name']} ({prop['address']}, {prop['city']}); the site is {how}."],
            "region": prop["region"]})
    return items


def fetch_permits(src, days):
    since = (date.today() - timedelta(days=days)).isoformat()
    return fetch_toronto(src, since) if src["kind"] == "toronto_permits" else fetch_socrata(src, since)


def rescore_to_scale3(analysis, title):
    """Permits saved with the old 0-5 rubric: recompute the 0-3 score from the saved checks."""
    if analysis.get("scale") == 3:
        return False
    rescore_old_toronto(analysis, title)
    c = analysis.setdefault("criteria", {})
    if "very_close" in c:  # old key name
        c["distance"] = c.pop("very_close")
    work = title.split(" — ")[0]
    desc = analysis.get("summary", "").rsplit(" at ", 1)[0]
    major, fitout, fire = classify_work(work, desc)
    homes = re.search(r"new homes: (\d+)", json.dumps(c))
    commercial = "commercial" in json.dumps(c).lower() and "new commercial space: yes" in json.dumps(c).lower()
    big = (c.get("big_project", {}).get("met", False) and "$" in c["big_project"].get("reason", "")
           and "Estimated cost $0" not in c["big_project"]["reason"]) or (homes and int(homes.group(1)) >= 50) or commercial and major
    dist = analysis.get("distance_m")
    c["major_work"] = {"met": major, "reason": f"Work type: {work}."}
    c["big_project"] = {"met": bool(big), "reason": c.get("big_project", {}).get("reason", "")}
    c.pop("retail_or_housing", None)
    c["new_tenant_fit_out"] = {"met": fitout and dist is not None and dist < 30,
                               "reason": "Fit-out for a new tenant at the RioCan property itself." if fitout else "No."}
    analysis["relevance_score"] = permit_score(major, bool(big), dist, fire, fitout)
    analysis["substantive"] = analysis["relevance_score"] >= 2
    analysis["scale"] = 3
    return True


def rescore_old_toronto(analysis, title):
    """Permits saved with the old 1.6 m per street number: recompute distance and score from the saved data."""
    import re as _re
    why = analysis.get("why_it_matters", "")
    m_old = _re.search(r"same street, (\d+) street numbers apart \(~\d+ m\)", why)
    if not m_old:
        return False
    gap = int(m_old.group(1))
    num, street, direction = parse_address(title.split(" — ", 1)[-1])
    dist, m = toronto_distance(street, direction, gap)
    c = analysis["criteria"]
    c.pop("very_close", None)
    c["distance"] = {"met": dist <= 250, "reason": f"About {dist:.0f} m from the property (estimated from street numbers)."}
    analysis["why_it_matters"] = why.replace(m_old.group(0), f"on the same street, {gap} street numbers apart "
                                             f"(about {dist:.0f} m, estimated at {m:.1f} m per street number)")
    analysis["distance_m"] = round(dist)
    return True
