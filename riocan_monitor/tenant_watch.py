"""Tenant Domino Detector (prototype).

Matches retail news against RioCan's top 30 tenants (RioCan's own official list and
brand footnotes) and flags possible exposure, weighted by each tenant's share of rent.
Prototype uses saved real news items; the final version would collect news daily.
"""
import json
import os
import re

from config import SAMPLE_DIR

SIGNAL = {  # event type -> (signal label, what it could mean for RioCan)
    "Closure": ("Risk", "could create vacancies and lost rent if RioCan locations are affected"),
    "Bankruptcy": ("Risk", "could put leases and rent collection at risk"),
    "Conversion": ("Watch", "may change the store format or traffic at affected centres"),
    "Expansion": ("Opportunity", "signals demand for new space that RioCan could lease"),
    "Opening": ("Opportunity", "signals demand for new space that RioCan could lease"),
}


def load_tenants():
    return _load("tenants.json")


def _load(name):
    with open(os.path.join(SAMPLE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


FALSE_POSITIVES = {"Metro": r"Metro\s+(Vancouver|Toronto|Region|Line|Transit|News|Area)",
                   "Winners": r"(lottery|award|prize)\s+winners|winners\s+(of|announced)"}


def _mentions(name, text):
    if name in FALSE_POSITIVES and re.search(FALSE_POSITIVES[name], text, re.IGNORECASE):
        text = re.sub(FALSE_POSITIVES[name], " ", text, flags=re.IGNORECASE)
    return re.search(r"\b" + re.escape(name) + r"\b", text, re.IGNORECASE)


def find_tenant(text, tenants):
    """Return (tenant, matched name, matched_by). Official names are tried before team aliases."""
    for field, label in (("brands", "RioCan footnote"), ("team_aliases", "Team-added alias")):
        for t in tenants:
            for name in t[field]:
                if _mentions(name, text):
                    return t, name, label
    return None, None, None


def run_tenant_watch():
    tenant_data = _load("tenants.json")
    tenants = tenant_data["tenants"]
    matched, unmatched = [], []
    for n in _load("tenant_news.json"):
        tenant, name, matched_by = find_tenant(n["title"] + " " + n["summary"], tenants)
        if not tenant:
            unmatched.append(n)
            continue
        signal, meaning = SIGNAL.get(n["event"], ("Watch", "may affect RioCan"))
        matched.append({
            **n,
            "tenant": tenant["name"], "brand": name, "matched_by": matched_by,
            "rank": tenant["rank"], "rent_pct": tenant["rent_pct"], "signal": signal,
            "explanation": (
                f"{name} belongs to {tenant['name']}, RioCan's #{tenant['rank']} tenant "
                f"({tenant['rent_pct']}% of annualized contractual gross rent). This {n['event'].lower()} {meaning}."
            ),
        })
    # Ranking rule (shown on screen): risks first, then watch, then opportunities; within each, bigger rent share first
    order = {"Risk": 0, "Watch": 1, "Opportunity": 2}
    matched.sort(key=lambda m: (order[m["signal"]], -m["rent_pct"]))
    return {"tenants": tenant_data, "matched": matched, "unmatched": unmatched}
