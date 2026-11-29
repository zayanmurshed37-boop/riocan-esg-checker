"""Refresh only baseline topics with newly linked Annual Report evidence.

Preserves yesterday's four unchanged metrics/industry results and checkpoints
each successful AI call, so a retry never spends credits on completed topics.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyzer import check_requirement
from config import AI_MODEL
from evidence_audit import audit_references, baseline_references
from gap_checker import LAST_GAP, REQUIREMENTS, retrieve_esg_passages


PROGRESS = Path(LAST_GAP).with_name("annual_refresh_progress.json")


def write_json(path, value):
    temporary = str(path) + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
    os.replace(temporary, path)


def main():
    with open(LAST_GAP, encoding="utf-8") as stream:
        previous = json.load(stream)
    if len(previous.get("results", [])) != len(REQUIREMENTS):
        raise RuntimeError("Previous baseline is incomplete; run a full baseline instead")
    if not all(old["requirement"] == req["requirement"] for old, req in zip(previous["results"], REQUIREMENTS)):
        raise RuntimeError("Checklist changed; run a full baseline instead")
    if any(datetime.fromtimestamp(os.stat(path).st_mtime).strftime("%Y-%m-%d %H:%M") > previous["checked"]
           for path in ("data/riocan_esg_report.pdf", "data/docs/RioCan-2026-ESG-Supplement.xlsx")):
        raise RuntimeError("ESG source files changed after the previous run; run a full baseline instead")

    progress = json.loads(PROGRESS.read_text()) if PROGRESS.exists() else {"previous_checked": previous["checked"], "model": AI_MODEL, "results": {}}
    if progress["previous_checked"] != previous["checked"] or progress["model"] != AI_MODEL:
        raise RuntimeError("Progress belongs to another baseline or model")
    for index, req in enumerate(REQUIREMENTS[:5], start=1):
        key = str(index)
        if key in progress["results"]:
            continue
        query = req["requirement"] + " " + req["keywords"]
        passages = retrieve_esg_passages(query, annual_anchors=req["annual_anchors"])
        print(f"Checking {index}/5: {req['requirement']}", flush=True)
        result = check_requirement(req, passages)
        progress["results"][key] = {"area": req["area"], "requirement": req["requirement"],
                                    **result, "screened_at": datetime.now().strftime("%Y-%m-%d %H:%M")}
        write_json(PROGRESS, progress)
        print(f"Saved {index}/5: {result['status']}", flush=True)

    results = [progress["results"][str(i)] for i in range(1, 6)]
    results.extend({**old, "screened_at": previous["checked"], "carried_forward": True}
                   for old in previous["results"][5:])
    gap = {"document": "RioCan 2026 ESG Report, 2026 ESG Supplement (2025 data), and 2025 Annual Report",
           "note": "Governance, strategy, and risk-process topics were refreshed with Annual Report passages linked by the Supplement's TCFD index. Four metrics/industry results were carried forward from the prior live check because their source passages did not change. These are screening suggestions, not compliance conclusions.",
           "results": results, "checked": datetime.now().strftime("%Y-%m-%d %H:%M"),
           "model": AI_MODEL, "prior_checked": previous["checked"]}
    audit = audit_references(baseline_references(gap))
    if audit["checked"] != audit["resolved"]:
        raise RuntimeError(f"Source location audit failed: {audit['problems']}")
    write_json(LAST_GAP, gap)
    print(f"Saved baseline: {len(results)} topics, {audit['resolved']} citations verified", flush=True)


if __name__ == "__main__":
    main()
