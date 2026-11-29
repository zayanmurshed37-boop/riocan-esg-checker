"""Agentic workflow: the steps every new record goes through (Minimum Expectations #4, Technical Implementation 2.2).

  1. Extract   (LLM call 1)  - the record's facts in a fixed format
  2. Look up   (code)        - RioCan facts the record touches: properties, tenants, peers, places
               (RAG)         - passages from RioCan's own documents (hybrid keyword + embedding search)
  3. Gate      (LLM call 2)  - "Is this relevant to RioCan? yes/no". A 'no' stops here with score 0.
  4. Score     (LLM call 3)  - 4-part explanation first, then a 0-3 score, using RioCan's definition,
                               worked examples, the facts and the passages
  5. Check     (code)        - score in range, place rule, every number / property name in the explanation
                               must appear in the record or the facts (otherwise it is flagged)
Duplicates are removed before step 1 (pipeline.py, embeddings).
"""
import json
import re

from relevance import ALERT, EXTRACT_PROMPT, GATE_PROMPT, MAX_SCORE, SCORE_PROMPT, place_rule

PEERS = ["Choice Properties", "SmartCentres", "CT REIT", "Crombie", "First Capital", "Primaris", "Allied",
         "Kimco", "Federal Realty", "Cominar", "Slate Grocery", "Plaza Retail", "Oxford Properties", "Cadillac Fairview"]


ABBR = [("street", "st"), ("avenue", "ave"), ("road", "rd"), ("boulevard", "blvd"), ("drive", "dr"),
        ("east", "e"), ("west", "w"), ("north", "n"), ("south", "s")]


def _norm_addr(s):
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower())
    for long, short in ABBR:
        s = re.sub(rf"\b{long}\b", short, s)
    return " ".join(s.split())


def lookup_facts(text, extracted=None):
    """Facts about RioCan that the record touches, found by code (no AI). Returns a list of short lines."""
    from regions import CITY_TO_REGION, NON_RIOCAN_PLACES, REGION_WEIGHT, aif_properties, properties
    from tenant_watch import find_tenant, load_tenants
    extracted = extracted or {}
    blob = " ".join([text or ""] + extracted.get("companies", []) + extracted.get("places", [])).lower()
    named = lambda w: re.search(r"(?<![a-z])" + re.escape(w.lower()) + r"(?![a-z])", blob) is not None  # noqa: E731
    facts = []
    if named("riocan"):
        facts.append("The record names RioCan itself.")
    t, brand, how = find_tenant(blob, load_tenants()["tenants"])
    if t:
        facts.append(f"Tenant: {brand} -> {t['name']}, RioCan's #{t['rank']} tenant ({t['rent_pct']}% of annualized rent"
                     + (f", {t['locations']} locations, {t['lease_term_yrs']} years of lease term left" if t.get("locations") else "")
                     + ").")
        names = [b.lower() for b in t["brands"] + t["team_aliases"]]
        at = [p for p in aif_properties() if any(n in m.lower() or m.lower() in n for m in p["major_tenants"] for n in names)]
        if at:
            facts.append(f"RioCan's AIF lists {t['name']} brands as a major tenant at {len(at)} RioCan properties, e.g. "
                         + "; ".join(f"{p['name']} ({p['city']})" for p in at[:5]) + ".")
    peers = [p for p in PEERS if named(p)]
    if peers:
        facts.append(f"Competing landlord(s) named: {', '.join(peers)}.")
    props = properties()
    hits = [p for p in props if len(p["name"]) > 10 and p["name"].lower() not in ("riocan",) and named(p["name"])]
    for p in hits[:5]:
        facts.append(f"RioCan property named: {p['name']} ({p['address']}, {p['city']}; {p['type'] or 'property'}).")
    nb = _norm_addr(blob)
    for p in aif_properties():  # RioCan's AIF schedule, incl. address-named sites such as "3180 Dufferin Street"
        n = _norm_addr(p["name"])
        if len(n) > 9 and re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", nb) \
                and not any(p["name"].lower() in f.lower() for f in facts):
            facts.append(f"RioCan property named: {p['name']} ({p['city']}, {p['province']}; RioCan owns "
                         f"{p['ownership_pct']}%; major tenants: {', '.join(p['major_tenants']) or 'none listed'}; "
                         f"{p['pct_leased']}% leased) - per RioCan's AIF.")
    seen = set()
    for city, region in sorted(CITY_TO_REGION.items(), key=lambda kv: -len(kv[0])):
        if region not in seen and named(city):
            seen.add(region)
            n = sum(1 for p in props if p["region"] == region)
            facts.append(f"Place: {city.title()} is in RioCan's {region} region ({n} properties, "
                         f"{REGION_WEIGHT.get(region)}% of fair value).")
    for p in props:  # smaller towns with a RioCan property (Barrie, Kingston, ...)
        c = p["city"].lower()
        if p["region"] == "Others" and c not in seen and named(c):
            seen.add(c)
            facts.append(f"Place: {p['city']} has a RioCan property ({p['name']}).")
    aif = aif_properties()
    for city in sorted({p["city"] for p in aif}, key=len, reverse=True):
        here = [p for p in aif if p["city"] == city]
        if named(city) and len(here) <= 6:
            facts.append(f"RioCan properties in {city}: " + "; ".join(
                f"{p['name']} ({', '.join(p['major_tenants'][:4]) or 'no major tenant listed'}; {p['pct_leased']}% leased)"
                for p in here) + ".")
    for place in NON_RIOCAN_PLACES:
        if named(place):
            facts.append(f"Place: {place.title()} - RioCan has no property there.")
    return facts or ["No RioCan property, tenant, competing landlord or RioCan city is named in the record."]


def _numbers(s):
    return {n.replace(",", "").rstrip(".") for n in re.findall(r"\d[\d,]*(?:\.\d+)?%?", s or "")}


def code_checks(result, record_text, facts, passages_text, extracted):
    """Check the model's answer with code. Returns a list of flags (empty = all good)."""
    flags = []
    known = " ".join([record_text, " ".join(facts), passages_text, json.dumps(extracted)])
    known_nums = _numbers(known)
    explanation = " ".join(str(result.get(k, "")) for k in ("what_happened", "touches", "effect"))
    bad_nums = sorted(n for n in _numbers(explanation) if n not in known_nums and n.rstrip("%") not in known_nums)
    if bad_nums:
        flags.append(f"Number(s) not found in the record or facts: {', '.join(bad_nums[:5])}")
    from regions import properties
    low = known.lower()
    bad_props = [p["name"] for p in properties() if len(p["name"]) > 10 and p["name"].lower() in explanation.lower()
                 and p["name"].lower() not in low]
    if bad_props:
        flags.append(f"Property name(s) not in the record or facts: {', '.join(bad_props[:3])}")
    return flags


def assess(record, ask, find_passages=None, checker="", extra_facts=None, apply_place_rule=False):
    """Run the workflow on one record. `ask(prompt)` returns the model's JSON; `find_passages(query)` does RAG.
    record = {title, text, source, outlet, date}. Returns the analysis dict stored for the dashboard."""
    title, text = record["title"], record.get("text") or ""
    base = dict(source=record.get("source", ""), title=title, date=record.get("date") or "unknown")

    # 1. Extract
    extracted = ask(EXTRACT_PROMPT.format(text=text[:4000] or "(headline only)", **base))
    # 2. Look up facts (code) + passages (RAG)
    facts = (extra_facts or []) + lookup_facts(f"{title} {text}", extracted)
    passages = find_passages(f"{title} {extracted.get('event', '')}") if find_passages else []
    from riocan_docs import cite
    passages_text = "\n\n".join(f"[{cite(p)}] {p['text']}" for p in passages)
    facts_text = "\n".join(f"- {f}" for f in facts)
    # 3. Gate: if code already found a direct link (RioCan, one of its properties or a top-30 tenant), the record
    #    goes straight to scoring; otherwise the model answers "relevant? yes/no"
    direct = [f for f in facts if f.startswith(("The record names RioCan", "RioCan property named", "Tenant:"))]
    if direct:
        gate = {"relevant": True, "reason": f"Code found a direct link: {direct[0]}", "by": "code"}
    else:
        gate = ask(GATE_PROMPT.format(checker=checker, extracted=json.dumps(extracted), facts=facts_text, **{
            k: v for k, v in base.items() if k != "date"}))
    steps = {"extracted": extracted, "facts": facts, "gate": gate}

    if not gate.get("relevant"):
        result = {"headline": title, "summary": extracted.get("event", ""), "what_happened": extracted.get("event", ""),
                  "touches": "none", "effect": "No effect on RioCan found.", "direction": "unclear", "way": "none",
                  "score": 0, "topic": extracted.get("event_type", "other").replace("_", " ").title(),
                  "status": "Final" if extracted.get("official_or_final") else "Announcement",
                  "confirmed": bool(extracted.get("official_or_final")), "next_step": "No action needed."}
    else:
        # 4. Score with explanation
        result = ask(SCORE_PROMPT.format(checker=checker, outlet=record.get("outlet") or base["source"],
                                         text=text[:4000] or "(headline only)", extracted=json.dumps(extracted),
                                         facts=facts_text, passages=passages_text or "(none found)", **base))
    # 5. Check with code
    try:
        sc = max(0, min(MAX_SCORE, int(result.get("score", 0))))
    except (TypeError, ValueError):
        sc = 0
    flags = code_checks(result, f"{title} {text} {base['date']}", facts, passages_text, extracted)  # the date is known too
    if apply_place_rule:
        sc, why = place_rule(f"{title} {text}", sc)
        if why:
            flags.append(why)
    steps["checks"] = flags
    result.update(
        relevance_score=sc, rubric="rel3", substantive=sc >= ALERT, steps=steps,
        why_it_matters=" ".join(x for x in [result.get("touches") and f"Touches: {result['touches']}.",
                                            result.get("effect"), f"Direction: {result.get('direction', 'unclear')}."] if x),
        evidence_pages=sorted({cite(p) for p in passages}),
        retrieval=passages[0]["retrieval"]["method"] if passages else None,
        source_text=text[:3000],
    )
    result.pop("score", None)
    return result


BASELINE_PROMPT = """How relevant is this news item to RioCan REIT, a Canadian shopping-centre landlord?
TITLE: {title}
TEXT: {text}
Return ONLY a JSON object: {{"score": 0-3 (0 not relevant, 3 highly relevant), "explanation": "one or two sentences"}}"""


def baseline(record, ask):
    """'Just ask the LLM' - one call, no definition, no facts, no evidence. Used only to compare in testing."""
    r = ask(BASELINE_PROMPT.format(title=record["title"], text=(record.get("text") or "")[:4000]))
    try:
        r["score"] = max(0, min(MAX_SCORE, int(r.get("score", 0))))
    except (TypeError, ValueError):
        r["score"] = 0
    return r
