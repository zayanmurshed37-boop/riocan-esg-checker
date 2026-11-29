"""Step 3b - Ask the AI model (DeepSeek via OpenRouter) to explain updates and check for gaps.

In Sample mode the answers are read from sample_data/ instead of calling the API.
"""
import json
import os
import re

import requests

from config import AI_MODEL, HAS_API_KEY, MAX_TOKENS, OPENROUTER_API_KEY, OPENROUTER_URL, SAMPLE_DIR

GAP_PROMPT = """You are screening RioCan REIT's ESG Report, ESG Supplement, and selected Annual Report passages against one requirement area
of CSDS 2 (Canada's climate disclosure standard, based on IFRS S2).

REQUIREMENT AREA: {area}
REQUIREMENT: {requirement}

RIOCAN DISCLOSURE PASSAGES (each has an evidence ID and source location):
{passages}

Decide only whether these passages contain evidence for this topic.
- "Covered": clear evidence in the passages. "Partial": some evidence, but the passages do not establish full coverage.
  "Gap": no evidence located in these passages. This means review needed, not that RioCan omitted a disclosure.
- Cite only the evidence IDs actually supporting your answer. Do not invent content or say a standard is mandatory.
- If the passages are insufficient, use "Partial" or "Gap" and explain the uncertainty.
- This is a screening suggestion, not a legal compliance conclusion.

Return ONLY a JSON object:
{{"status": "Covered | Partial | Gap", "evidence": "1-3 sentences", "action": "one suggested review action", "evidence_ids": ["E1"]}}"""


class CreditError(RuntimeError):
    """402/403 from OpenRouter: credit or the key's limit is used up. Stop instead of retrying."""


def post_openrouter(url, body, waits=(5, 15, 45)):
    """POST to OpenRouter. 429 (too many requests) or a 5xx: wait and retry, longer each time.
    402/403 (credit or key limit used up): raise CreditError so the run stops and the item is retried later."""
    import time
    for wait in (*waits, None):
        resp = requests.post(url, json=body, timeout=120,
                             headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", "Content-Type": "application/json"})
        if resp.status_code in (402, 403):
            raise CreditError(f"OpenRouter {resp.status_code} (credit or key limit used up): {resp.text[:200]}")
        if (resp.status_code == 429 or resp.status_code >= 500) and wait is not None:
            time.sleep(wait)
            continue
        return resp


def _post(prompt, extras):
    return post_openrouter(OPENROUTER_URL, {"model": AI_MODEL, "max_tokens": MAX_TOKENS, "temperature": 0,  # same input -> same answer
                                            "messages": [{"role": "user", "content": prompt}], **extras})


def _ask_ai(prompt, tries=2):
    """Send one prompt to the model on OpenRouter and return the JSON object it answers with."""
    if not HAS_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY is missing. Put it in the .env file, or use Sample mode.")
    # Ask for plain JSON with "thinking" switched off, so the 2,048-token limit is spent on the answer
    extras = {"reasoning": {"enabled": False}, "response_format": {"type": "json_object"}}
    last = ""
    for _ in range(tries):
        resp = _post(prompt, extras)
        if resp.status_code == 400 and extras:  # model does not accept these options: retry without them
            extras = {}
            resp = _post(prompt, extras)
        if resp.status_code != 200:
            raise RuntimeError(f"OpenRouter error {resp.status_code}: {resp.text[:300]}")
        choice = resp.json()["choices"][0]
        text = choice["message"].get("content") or ""
        match = re.search(r"\{.*\}", text, re.DOTALL)  # tolerate extra words around the JSON
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        last = f"finish_reason={choice.get('finish_reason')}, text={text[:150]!r}"
    raise RuntimeError(f"The model did not return valid JSON ({last})")


def _load_sample(name):
    with open(os.path.join(SAMPLE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def _format_passages(passages):
    from riocan_docs import cite
    return "\n\n".join(f"[E{i}] {cite(p)}: {p['text']}" for i, p in enumerate(passages, 1)) or "(none found)"


def analyse_update(source, item, text, offline=False, checker="", extra_facts=None, find_passages=None,
                   apply_place_rule=False):
    """Analyse one new or revised record with the agentic workflow (workflow.py)."""
    if offline:
        result = _load_sample("cached_analyses.json").get(item["url"]) or {
            "headline": item["title"], "summary": "Not pre-analysed in Sample mode.", "topic": "Other",
            "status": "Unknown", "why_it_matters": "Switch to Live mode to analyse this item.",
            "next_step": "—", "relevance_score": 0, "rubric": "rel3", "steps": {}}
        return result
    from workflow import assess
    record = {"title": item["title"], "text": text, "source": source, "outlet": item.get("outlet"),
              "date": item.get("date")}
    return assess(record, _ask_ai, find_passages=find_passages, checker=checker, extra_facts=extra_facts,
                  apply_place_rule=apply_place_rule)


def check_requirement(req, passages):
    from riocan_docs import cite

    result = _ask_ai(GAP_PROMPT.format(
        area=req["area"], requirement=req["requirement"], passages=_format_passages(passages)
    ))
    if result.get("status") not in {"Covered", "Partial", "Gap"}:
        result["status"] = "Review needed"
    ids = result.get("evidence_ids") or []
    if not isinstance(ids, list):
        ids = []
    selected = []
    for value in ids:
        if isinstance(value, str) and re.fullmatch(r"E\d+", value):
            index = int(value[1:]) - 1
            if 0 <= index < len(passages) and index not in selected:
                selected.append(index)
    if not selected and result["status"] in {"Covered", "Partial"}:
        result["status"] = "Review needed"
        result["action"] = "Check the source passages; the model did not cite evidence for this finding."
    result["evidence_refs"] = [{"label": cite(passages[i]),
                                "url": (passages[i].get("url", "") +
                                        (f"#page={passages[i]['page']}" if passages[i].get("page") else ""))}
                               for i in selected]
    result.pop("evidence_ids", None)
    return result


def sample_gap_check():
    return _load_sample("cached_gap_check.json")
