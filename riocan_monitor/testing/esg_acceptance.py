"""Reproducible public-source ESG screen check. Preflight uses no OpenRouter credits.

Run from riocan_monitor/: python testing/esg_acceptance.py --preflight
After inspecting the source manifest: python testing/esg_acceptance.py --run
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import analyzer  # noqa: E402
import fetcher  # noqa: E402
from evidence_audit import audit_references  # noqa: E402
from guidance_checker import AI_MODEL, PROMPT_VERSION, _official_url, compare_monitored_update  # noqa: E402

HERE = Path(__file__).resolve().parent
CASES = HERE / "esg_acceptance_cases.json"
PREFLIGHT = HERE / "esg_source_preflight.json"
RESULTS = HERE / "esg_acceptance_results.json"


def save(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def load_cases():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    ids = [case["id"] for case in cases]
    if len(ids) != len(set(ids)):
        raise ValueError("Acceptance case IDs must be unique")
    if any(not _official_url(case["url"]) for case in cases):
        raise ValueError("Acceptance cases must use allowed official sources")
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--preflight", action="store_true", help="Fetch and inspect sources without AI")
    choice.add_argument("--run", action="store_true", help="Run one cached Live comparison per case")
    parser.add_argument("--limit", type=int, default=0, help="Stop after this many cases (for smoke tests)")
    parser.add_argument("--ids", default="", help="Comma-separated case IDs for a focused rerun")
    args = parser.parse_args()
    cases = load_cases()
    if args.ids:
        selected = set(args.ids.split(","))
        cases = [case for case in cases if case["id"] in selected]
        if {case["id"] for case in cases} != selected:
            raise ValueError("Unknown acceptance case ID")
    cases = cases[:args.limit or None]

    original_download = fetcher._download

    @lru_cache(maxsize=32)
    def cached_download(url, method="GET", binary=False):
        return original_download(url, method=method, binary=binary)

    preflight = {"checked_at": datetime.now().astimezone().isoformat(timespec="minutes"), "cases": []}
    old = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    if old.get("prompt_version") != PROMPT_VERSION or old.get("model") != AI_MODEL:
        old = {}
    results = {"checked_at": datetime.now().astimezone().isoformat(timespec="minutes"),
               "model": AI_MODEL, "prompt_version": PROMPT_VERSION, "cases": old.get("cases", {})}
    real_post = analyzer.post_openrouter
    usage = []

    def metered_post(url, body, *other, **kw):
        response = real_post(url, body, *other, **kw)
        if response.status_code == 200:
            usage.append({"endpoint": "embedding" if "embeddings" in url else "chat",
                          **response.json().get("usage", {})})
        return response

    with patch.object(fetcher, "_download", side_effect=cached_download), \
         patch.object(analyzer, "post_openrouter", side_effect=metered_post):
        for case in cases:
            item = {key: case.get(key, "") for key in ("url", "title", "date", "outlet", "focus")}
            source_text = fetcher.get_article_text(item["url"], max_chars=12000, focus=item["focus"])
            source_ok = not source_text.startswith("(Could not read article text:") and len(source_text) >= 200
            preflight["cases"].append({"id": case["id"], "source_ok": source_ok,
                                      "source_sha256": hashlib.sha256(source_text.encode()).hexdigest()
                                      if source_ok else "",
                                      "source_location": source_text[:90] if source_ok else "",
                                      "error": "" if source_ok else source_text[:250]})
            save(PREFLIGHT, preflight)
            if not args.run or not source_ok:
                print(f"{case['id']}: {'source ready' if source_ok else 'SOURCE ERROR'}", flush=True)
                continue
            prior = results["cases"].get(case["id"], {})
            if (prior.get("guidance", {}).get("source_sha256") ==
                    preflight["cases"][-1]["source_sha256"]):
                if prior.get("expected_stage") != case["expected_stage"]:
                    prior["expected_stage"] = case["expected_stage"]
                    save(RESULTS, results)
                print(f"{case['id']}: saved result reused", flush=True)
                continue
            usage.clear()
            try:
                result = compare_monitored_update(item)
                citations = audit_references(result["comparison"].get("evidence_refs", []))
                record = {"expected_stage": case["expected_stage"], "stage": result["guidance"]["stage"],
                          "finding": result["comparison"]["finding"],
                          "guidance": result["guidance"], "comparison": result["comparison"],
                          "citations_checked": citations["checked"],
                          "citations_resolved": citations["resolved"],
                          "citation_problems": citations["problems"], "usage": list(usage)}
                results["cases"][case["id"]] = record
                save(RESULTS, results)
                print(f"{case['id']}: {record['stage']} / {record['finding']} · "
                      f"citations {citations['resolved']}/{citations['checked']} · "
                      f"new API calls {len(usage)}", flush=True)
            except Exception as error:
                results["cases"][case["id"]] = {"error": str(error)[:300], "usage": list(usage)}
                save(RESULTS, results)
                print(f"{case['id']}: ERROR {str(error)[:150]}", flush=True)

    if args.run:
        completed = [(case, results["cases"].get(case["id"], {})) for case in cases]
        completed = [(case, record) for case, record in completed if "stage" in record]
        matches = sum(record["stage"] == case["expected_stage"] for case, record in completed)
        resolved = sum(record["citations_resolved"] for _, record in completed)
        checked = sum(record["citations_checked"] for _, record in completed)
        print(f"Completed {len(completed)}/{len(cases)}; source-stage agreement {matches}/{len(completed)}; "
              f"citation locations {resolved}/{checked}. These are structural checks, not a compliance accuracy rate.")


if __name__ == "__main__":
    main()
