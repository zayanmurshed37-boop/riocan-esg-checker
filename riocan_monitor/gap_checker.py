"""ESG Gap Checker: screen CSDS 2 topics against RioCan's public disclosures.

The checklist follows the structure of CSDS 2 / IFRS S2 (governance, strategy,
risk management, metrics and targets). "Keywords" are used to find the most
relevant passages of the RioCan report for each requirement.
"""
from analyzer import check_requirement, sample_gap_check
import hashlib
import json
import os
from datetime import datetime

from config import DB_PATH, HAS_API_KEY, RIOCAN_DOCS, SAMPLE_DIR

LAST_GAP = os.path.join(os.path.dirname(DB_PATH), "last_gap_check.json")

REQUIREMENTS = [
    {"area": "Governance", "requirement": "Board and management oversight of climate-related risks and opportunities",
     "keywords": "board committee oversight governance climate accountability management",
     "annual_anchors": ("Board Oversight The Board", "Management Our President")},
    {"area": "Strategy", "requirement": "Climate-related risks and opportunities and their effect on the business",
     "keywords": "climate risks opportunities strategy business impact financial",
     "annual_anchors": ("Strategy Per our climate", "reduce demand for space at affected properties",
                        "earnings, liquidity or capital resources")},
    {"area": "Strategy", "requirement": "Climate resilience / scenario analysis",
     "keywords": "scenario analysis resilience physical risk SSP value at risk 2050",
     "annual_anchors": ("SSP1-2.6", "Net-zero 2050")},
    {"area": "Strategy", "requirement": "Climate transition plan",
     "keywords": "transition plan decarbonization roadmap emissions reduction actions",
     "annual_anchors": ("hybrid rooftop HVAC systems",)},
    {"area": "Risk management", "requirement": "Process to identify, assess and manage climate risks",
     "keywords": "risk management framework identify assess climate enterprise",
     "annual_anchors": ("integrated climate-related risks into our Enterprise",
                        "dedicated physical climate risk framework")},
    {"area": "Metrics", "requirement": "Scope 1 and Scope 2 GHG emissions",
     "keywords": "scope emissions greenhouse ghg assured assurance electricity"},
    {"area": "Metrics", "requirement": "Scope 3 GHG emissions",
     "keywords": "scope 3 tenant downstream-leased assets capital goods emissions"},
    {"area": "Targets", "requirement": "Climate-related targets and progress",
     "keywords": "SBTi net-zero 2030 2050 base year target progress emissions"},
    {"area": "Industry metrics", "requirement": "Real estate industry metrics (energy, water, tenant sustainability)",
     "keywords": "energy water sasb tenant green lease boma certification"},
]


def baseline_source_versions():
    """Record exact public document bytes used for a baseline screen."""
    versions = []
    for doc in RIOCAN_DOCS:
        if doc["id"] not in {"esg", "esg_supplement", "annual"}:
            continue
        digest = hashlib.sha256()
        with open(doc["path"], "rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        versions.append({"name": doc["name"], "url": doc["url"], "sha256": digest.hexdigest()})
    return versions


def retrieve_esg_passages(query, annual_anchors=()):
    """Search ESG disclosures; add Annual Report passages linked by the TCFD index."""
    from riocan_docs import available_docs, find_relevant, load_passages

    document_ids = {doc["id"] for doc in available_docs()}
    missing = {"esg", "esg_supplement"} - document_ids
    if annual_anchors and "annual" not in document_ids:
        missing.add("annual")
    if missing:
        raise FileNotFoundError(f"ESG check needs RioCan source documents; missing: {', '.join(sorted(missing))}")
    method = "hybrid" if HAS_API_KEY else "keyword"
    passages = find_relevant(query, top_k=3, method=method, docs=["esg"])
    supplement = find_relevant(query, top_k=18, method=method, docs=["esg_supplement"])
    seen_rows = set()
    for passage in supplement:
        row = (passage["sheet"], passage["cells"])
        if row not in seen_rows:
            passages.append(passage)
            seen_rows.add(row)
        if len(seen_rows) == 8:
            break
    lower_query = query.lower()
    focus_cells = set()
    if "scope 1 and scope 2" in lower_query:
        focus_cells.update({("Climate", "A39:G39"), ("Climate", "A40:G40"),
                            ("Climate", "A41:G41")})
    if "scope 3" in lower_query:
        focus_cells.add(("Climate", "A42:G42"))
    if "targets and progress" in lower_query:
        focus_cells.update({("Climate", "A39:G39"), ("Climate", "A40:G40"),
                            ("Climate", "A42:G42")})
    if "real estate industry metrics" in lower_query:
        focus_cells.update({("Environment", "A45:G45"), ("Environment", "A67"),
                            ("Environment", "A159"), ("Environment", "A168:G168")})
    if focus_cells:
        seen_text = {p["text"] for p in passages}
        for passage in load_passages():
            row = (passage.get("sheet"), passage.get("cells"))
            if row in focus_cells and passage["text"] not in seen_text:
                passages.append(passage)
                seen_text.add(passage["text"])
    if annual_anchors:
        annual = [p for p in load_passages() if p.get("doc_id") == "annual"]
        seen_text = set()
        for anchor in annual_anchors:
            matches = [p for p in annual if anchor in p["text"]]
            if not matches:
                raise RuntimeError(f"Annual Report evidence anchor is missing: {anchor}")
            match = max(matches, key=lambda p: len(p["text"]) - p["text"].index(anchor))
            if match["text"] not in seen_text:
                passages.append({**match, "retrieval": {"method": "TCFD index-linked passage"}})
                seen_text.add(match["text"])
    return passages


def run_gap_check(offline=False, log=print):
    if offline:
        return sample_gap_check()
    if not HAS_API_KEY:
        raise RuntimeError("Live ESG screening needs an OpenRouter key. Use Sample mode for the prepared demonstration.")

    results = []
    for req in REQUIREMENTS:
        log(f"Checking: {req['requirement']}")
        query = req["requirement"] + " " + req["keywords"]
        passages = retrieve_esg_passages(query, annual_anchors=req.get("annual_anchors", ()))
        r = check_requirement(req, passages)
        results.append({"area": req["area"], "requirement": req["requirement"], **r})
    gap = {
        "document": "RioCan 2026 ESG Report, 2026 ESG Supplement (2025 data), and 2025 Annual Report",
        "note": "Searched the ESG Report and Supplement, plus Annual Report passages identified by the Supplement's TCFD index. PDF pages and workbook cells identify passages to review.",
        "results": results,
        "sources": baseline_source_versions(),
        "checked": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    with open(LAST_GAP, "w", encoding="utf-8") as f:
        json.dump(gap, f)
    return gap


def last_gap_check():
    """The last Live result if there is one, otherwise the saved sample (labelled as such)."""
    try:
        with open(LAST_GAP, encoding="utf-8") as f:
            gap = json.load(f)
        return gap, f"Last check: {gap.get('checked', 'earlier')}"
    except (OSError, ValueError):
        return sample_gap_check(), "Sample result (pre-computed). Click 'Run gap check' in Live mode for a new one."


def saved_live_snapshot():
    """Dated, public-source result for an offline presentation without API calls."""
    path = os.path.join(SAMPLE_DIR, "saved_live_gap_check.json")
    with open(path, encoding="utf-8") as stream:
        return json.load(stream)


def search_public_evidence(query, limit=5):
    """Find public RioCan passages with keywords only; never calls OpenRouter."""
    from riocan_docs import cite, find_relevant

    query = " ".join(query.split())
    if len(query) < 8:
        raise ValueError("Enter at least eight characters from the guidance or topic to search.")
    if len(query) > 1000:
        raise ValueError("Keep the search text under 1,000 characters.")
    matches = find_relevant(query, top_k=limit * 4, method="keyword",
                            docs=["esg", "esg_supplement", "annual"])
    results, seen = [], set()
    for passage in matches:
        key = (passage["doc_id"], passage.get("page"), passage.get("sheet"), passage.get("cells"))
        if key in seen:
            continue
        seen.add(key)
        results.append({"label": cite(passage),
                        "url": passage["url"] + (f"#page={passage['page']}" if passage.get("page") else ""),
                        "excerpt": passage["text"]})
        if len(results) == limit:
            break
    return results
