"""Compare a monitored official guidance update with RioCan's public ESG disclosures."""
import hashlib
import json
import os
import re
from datetime import datetime
from urllib.parse import urlparse

from analyzer import _ask_ai, _format_passages
from config import AI_MODEL, DB_PATH, HAS_API_KEY, RIOCAN_DOCS, SAMPLE_DIR
from gap_checker import retrieve_esg_passages
from riocan_docs import cite

CHECKS_PATH = os.path.join(os.path.dirname(DB_PATH), "guidance_checks.json")
REVIEWS_PATH = os.path.join(os.path.dirname(DB_PATH), "guidance_reviews.json")
REVIEW_STATUSES = ("Not reviewed", "Needs follow-up", "Confirmed action", "Dismissed")
OFFICIAL_HOSTS = ("frascanada.ca", "ifrs.org", "osc.ca", "gresb.com")
PROMPT_VERSION = "2026-11-29-finding-threshold-5"
REFERENCE_GUIDANCE = {
    "url": "https://www.frascanada.ca/en/sustainability/projects/amendments-csds2-ghg-emissions/in-brief-amendments-csds2-amendments-ghg-emissions",
    "title": "Proposed amendments to CSDS 2: GHG emissions disclosures",
    "date": "2026-05-20",
    "outlet": "Canadian Sustainability Standards Board",
}
REFERENCE_GRESB = {
    "url": "https://cdn.svc.gresb.com/gresb-prd-public/2025/Foundation/Real_Estate_Standard_2026_Updates.pdf",
    "title": "2026 GRESB Real Estate Standard Updates",
    "date": "2025-10-29",
    "outlet": "GRESB",
    "focus": "Reclassification of GHG Scope",
}

EXTRACT_PROMPT = """Read this official ESG or climate-reporting update. Identify one concrete change in
disclosure guidance, if present. If several changes appear, choose the one most relevant to a Canadian
real estate investment trust's environmental reporting. Prefer a general GHG measurement or disclosure
change over a carve-out specific to banking, insurance, derivatives, or financed emissions, unless the
source establishes that the latter applies to a real estate issuer. State any condition on the change,
including a jurisdictional or stock-exchange requirement. Distinguish a proposal from a final standard
and a routine news item.
If FOCUS SECTION is supplied, identify only the change in that section. Ignore other changes in the
same document. If the selected section does not establish a concrete change, say so.
Final means the publisher has adopted the change, even if it takes effect in a future year.
Proposal means an exposure draft or consultation that has not been adopted. Do not infer Proposal
from a future effective date alone.
Do not infer that a proposal is binding on RioCan.

TITLE: {title}
PUBLISHER: {publisher}
DATE: {published}
FOCUS SECTION (if supplied): {focus}
SOURCE TEXT: {text}

Return only JSON with keys:
{{"stage":"Proposal|Final|Routine|Unclear", "change":"one precise paraphrased change or empty string",
"effective_date":"date stated in the source, or unknown", "applicability":"why this might or might not concern a Canadian real estate issuer"}}"""

COMPARE_PROMPT = """Screen a change in public ESG reporting guidance against RioCan's public disclosure passages.
This is a research aid, not a legal compliance determination. A passage missing from this selection is not
proof that RioCan omitted the disclosure. Distinguish a proposed change from a final requirement.
For GRESB guidance, describe any effect on a GRESB submission as conditional on participation and
the relevant assets. Never use the phrase "binding on RioCan" (including "not binding unless").
Describe benchmark participation separately from legal obligations; the source alone cannot establish
a Canadian legal duty for RioCan.

GUIDANCE: {change}
STAGE: {stage}
EFFECTIVE DATE: {effective_date}
POSSIBLE APPLICABILITY: {applicability}

RIOCAN PASSAGES (cite only IDs that support your explanation):
{passages}

Use at most three evidence IDs, choosing the passages closest to the specific change. A related passage
does not establish that RioCan has adopted the proposed change. Do not infer applicability from the
source's effective date alone. If relevance to RioCan is uncertain, say so in the review action.
Use "Review needed" only when a concrete environmental reporting change has a plausible connection to
RioCan's public activities and a specific unresolved reporting question. Use "Insufficient evidence"
when the supplied material cannot establish a required applicability condition, such as adoption of
IFRS S2 or a relevant asset category. Use "No immediate action" for routine items, deferred changes
with no current reporting effect, or changes clearly unrelated to RioCan's environmental reporting.
Do not turn a speculative future legal requirement into a current review alert.

Return only JSON with keys:
{{"finding":"Review needed|No immediate action|Insufficient evidence",
"applicability":"one sentence", "explanation":"what the cited RioCan passages actually show, without inventing facts",
"review_action":"one concrete check for a human reviewer", "evidence_ids":["E1"]}}"""


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as stream:
            return json.load(stream)
    except (OSError, ValueError):
        return {}


def _safe_applicability(value):
    """Remove a misleading legal-duty phrase if a model still emits one."""
    text = str(value or "Unclear")
    if re.search(r"\bbinding on RioCan\b", text, re.IGNORECASE):
        return ("This source does not establish a legal duty for RioCan. Its relevance depends on "
                "the framework, RioCan's participation, and the assets or disclosures in scope.")
    return text


def _outside_environmental_scope(change):
    words = change.lower()
    social = any(term in words for term in ("gender ratio", "gender option", "human capital"))
    environmental = any(term in words for term in
                        ("ghg", "climate", "energy", "emissions", "water", "waste", "carbon"))
    return social and not environmental


def _write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
    os.replace(temporary, path)


PREPARED_EXAMPLES = {
    "gresb": "guidance_gresb_2026.json",
    "cssb": "guidance_comparison.json",
}


def demo_comparison(example="cssb"):
    """Read a dated, source-linked comparison without fetching or using AI."""
    with open(os.path.join(SAMPLE_DIR, PREPARED_EXAMPLES[example]), encoding="utf-8") as stream:
        return json.load(stream)


def _official_url(url):
    parsed = urlparse(url)
    return (parsed.scheme == "https" and parsed.hostname is not None and
            any(parsed.hostname == host or parsed.hostname.endswith("." + host) for host in OFFICIAL_HOSTS))


def monitored_guidance():
    """A verified CSSB source, followed by relevant official monitor candidates."""
    from storage import analysed_items

    items = [item for item in analysed_items()
             if item["checker"] == "esg" and item["is_primary"]
             and item["analysis"].get("rubric") != "duplicate"
             and not item["analysis"].get("revision", {}).get("simulated")
             and "[Simulated example]" not in item["title"]
             and _official_url(item["url"])
             and _guidance_candidate(item["title"])
             and item["url"].split("#revised-")[0]
             not in {REFERENCE_GUIDANCE["url"], REFERENCE_GRESB["url"]}]
    return [REFERENCE_GRESB, REFERENCE_GUIDANCE] + sorted(items, key=_date_key, reverse=True)[:20]


def _guidance_candidate(title):
    words = title.lower()
    if not any(term in words for term in
               ("climate", "sustainab", "esg", "ghg", "greenhouse", "disclos", "ifrs s", "csds", "sasb")):
        return False
    return not any(term in words for term in
                   ("committee", "advisory council", "investor warning", "fraud", "podcast", "agenda",
                    "meeting papers", "public sector", "survey:", "response letter", "reflections"))


def _date_key(item):
    for date_format in ("%Y-%m-%d", "%B %d, %Y"):
        try:
            return datetime.strptime(item["date"], date_format)
        except (ValueError, TypeError):
            continue
    return datetime.min


def _source_id(url, focus=""):
    """A focused section of a multi-update document is its own comparison case."""
    identity = url if not focus else f"{url}\nsection:{focus.strip().lower()}"
    return hashlib.sha256(identity.encode()).hexdigest()[:16]


def _disclosure_stamp():
    documents = [doc for doc in RIOCAN_DOCS if doc["id"] in {"esg", "esg_supplement"}]
    details = []
    for doc in documents:
        stat = os.stat(doc["path"])
        details.append(f"{doc['id']}:{stat.st_size}:{stat.st_mtime_ns}")
    return hashlib.sha256((AI_MODEL + "|" + PROMPT_VERSION + "|" + "|".join(details)).encode()).hexdigest()


def _disclosure_sources():
    sources = []
    for doc in RIOCAN_DOCS:
        if doc["id"] not in {"esg", "esg_supplement"}:
            continue
        digest = hashlib.sha256()
        with open(doc["path"], "rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        sources.append({"name": doc["name"], "url": doc["url"], "sha256": digest.hexdigest()})
    return sources


def compare_monitored_update(item):
    """Fetch one official article, then extract and compare its disclosure change."""
    if not HAS_API_KEY:
        raise RuntimeError("Live guidance comparison needs an OpenRouter key.")
    url = item["url"].split("#revised-")[0]
    if not _official_url(url):
        raise ValueError("Select an official CSSB, ISSB, OSC or GRESB source.")

    from fetcher import get_article_text

    source_text = get_article_text(url, max_chars=12000, focus=item.get("focus", ""))
    if source_text.startswith("(Could not read article text:") or len(source_text) < 200:
        raise RuntimeError("The official article could not be read. Open the source and verify it manually.")
    source_hash = hashlib.sha256(source_text.encode()).hexdigest()
    disclosure_stamp = _disclosure_stamp()
    item_stamp = hashlib.sha256(json.dumps({field: item.get(field, "") for field in
                                           ("title", "date", "outlet", "focus")},
                                          sort_keys=True).encode()).hexdigest()
    cache = _read_json(CHECKS_PATH)
    key = _source_id(url, item.get("focus", ""))
    if (key in cache and cache[key].get("source_hash") == source_hash and
            cache[key].get("disclosure_stamp") == disclosure_stamp and
            cache[key].get("item_stamp") == item_stamp):
        result = cache[key]["result"]
        result.setdefault("model", AI_MODEL)
        result.setdefault("prompt_version", PROMPT_VERSION)
        result.setdefault("disclosure_sources", _disclosure_sources())
        return result

    change = _ask_ai(EXTRACT_PROMPT.format(
        title=item["title"], publisher=item.get("outlet") or "official source",
        published=item.get("date") or "unknown", focus=item.get("focus") or "none", text=source_text
    ))
    stage = change.get("stage")
    if stage not in {"Proposal", "Final", "Routine", "Unclear"}:
        stage = "Unclear"
    if (url == REFERENCE_GRESB["url"] and item.get("focus") and
            stage == "Routine" and str(change.get("change") or "").strip()):
        # The GRESB Foundation published this as an approved 2026 Standard update.
        # A deferred reporting effect does not turn an adopted timeline change into news.
        stage = "Final"
    guidance = {"title": item["title"], "publisher": item.get("outlet") or "official source",
                "published": item.get("date") or "unknown", "stage": stage, "url": url,
                "change": str(change.get("change") or "").strip(),
                "effective_date": str(change.get("effective_date") or "unknown").strip(),
                "source_sha256": source_hash, "source_excerpt": source_text[:1800],
                "retrieved_at": datetime.now().astimezone().isoformat(timespec="minutes")}
    if _outside_environmental_scope(guidance["change"]):
        comparison = {"finding": "Outside current screen",
                      "applicability": "This update concerns social or human-capital reporting, outside this climate and environmental comparison.",
                      "explanation": "No environmental disclosure comparison was made for this update.",
                      "review_action": "Assess this separately if RioCan is reviewing broader ESG reporting.",
                      "evidence_refs": []}
    elif stage == "Routine" or not guidance["change"]:
        comparison = {"finding": "No immediate action", "applicability": _safe_applicability(change.get("applicability")),
                      "explanation": "The source did not establish a concrete change in disclosure guidance to compare.",
                      "review_action": "Verify the source if this item seems substantive.", "evidence_refs": []}
    else:
        passages = retrieve_esg_passages(guidance["change"] + " " + str(change.get("applicability") or ""))
        answer = _ask_ai(COMPARE_PROMPT.format(
            change=guidance["change"], stage=stage, effective_date=guidance["effective_date"],
            applicability=change.get("applicability") or "unknown", passages=_format_passages(passages)
        ))
        finding = answer.get("finding")
        if finding not in {"Review needed", "No immediate action", "Insufficient evidence"}:
            finding = "Insufficient evidence"
        selected = []
        ids = answer.get("evidence_ids") if isinstance(answer.get("evidence_ids"), list) else []
        for value in ids:
            if isinstance(value, str) and re.fullmatch(r"E\d+", value):
                index = int(value[1:]) - 1
                if 0 <= index < len(passages) and index not in selected and len(selected) < 3:
                    selected.append(index)
        if finding == "Review needed" and not selected:
            finding = "Insufficient evidence"
        comparison = {
            "finding": finding,
            "applicability": _safe_applicability(answer.get("applicability") or
                                                  change.get("applicability") or "Unclear"),
            "explanation": str(answer.get("explanation") or "No explanation returned."),
            "review_action": str(answer.get("review_action") or "Verify the source manually."),
            "evidence_refs": [{"label": cite(passages[index]),
                               "url": passages[index].get("url", "") +
                                      (f"#page={passages[index]['page']}" if passages[index].get("page") else "")}
                              for index in selected],
        }
    result = {"id": key, "mode": "Live", "model": AI_MODEL, "prompt_version": PROMPT_VERSION,
              "disclosure_sources": _disclosure_sources(),
              "guidance": guidance, "comparison": comparison,
              "checked": datetime.now().astimezone().isoformat(timespec="minutes")}
    cache[key] = {"source_hash": source_hash, "disclosure_stamp": disclosure_stamp,
                  "item_stamp": item_stamp, "result": result}
    _write_json(CHECKS_PATH, cache)
    return result


def get_review(guidance_id):
    return _read_json(REVIEWS_PATH).get(guidance_id, {"status": "Not reviewed", "note": ""})


def save_review(guidance_id, status, note=""):
    if status not in REVIEW_STATUSES:
        raise ValueError("Unknown review status")
    reviews = _read_json(REVIEWS_PATH)
    reviews[guidance_id] = {"status": status, "note": note.strip(),
                            "updated": datetime.now().astimezone().isoformat(timespec="minutes")}
    _write_json(REVIEWS_PATH, reviews)
    return reviews[guidance_id]
