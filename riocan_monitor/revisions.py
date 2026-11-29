"""Revision detection: finds changes to EXISTING official pages (not only new articles).

Each watched page (kind "page_watch" in sources.json) is downloaded every run and compared,
line by line, with the copy saved last time. If lines were added or removed, a "Revised" item
is created and the AI explains whether the change matters to RioCan.
First run: the page is only saved (baseline), nothing is reported.
"""
import json
import os
from datetime import date

import storage
from analyzer import analyse_update
from config import SAMPLE_DIR
from fetcher import get_page_lines

MAX_LINES = 12  # changed lines shown / given to the AI


def compare(old_lines, new_lines):
    """Return (added, removed) lines. Lines that only moved are ignored."""
    old, new = set(old_lines), set(new_lines)
    return [l for l in new_lines if l not in old], [l for l in old_lines if l not in new]


def _revision_item(src, today):
    return {"url": f"{src['url']}#revised-{today}", "title": f"Revised: {src['name']}", "date": today,
            "outlet": src["name"], "outlet_url": src["url"], "is_primary": True, "reliability": "High",
            "region": src.get("region", "National")}


def _sample_revision(src, log):
    """Sample mode: show one clearly labelled, simulated revision so the feature can be demonstrated."""
    path = os.path.join(SAMPLE_DIR, "revision_example.json")
    with open(path, encoding="utf-8") as f:
        ex = json.load(f)
    if ex["source_id"] != src["id"]:
        return 0
    item = _revision_item(src, ex["date"])
    if item["url"] in storage.known_urls(src["id"]):
        return 0
    storage.save_item(item, src, ex["analysis"])
    log(f"  {src['name']}: sample revision shown (simulated for the demo).")
    return 1


def check_page(src, offline, log, checker_label):
    if offline:
        return _sample_revision(src, log)
    lines = get_page_lines(src["url"])
    saved = storage.get_page(src["url"])
    if not saved:
        storage.save_page(src["url"], lines)
        log(f"  {src['name']}: first check, page saved as the baseline ({len(lines)} lines).")
        return 0
    old_lines, old_date = saved
    added, removed = compare(old_lines, lines)
    if not added and not removed:
        storage.save_page(src["url"], lines)
        log(f"  {src['name']}: no change since {old_date}.")
        return 0

    today = date.today().isoformat()
    item = _revision_item(src, today)
    change_text = ("This official page was REVISED (it is not a new article).\n"
                   f"Compared with the copy saved on {old_date}:\n"
                   "Lines ADDED:\n" + ("\n".join(f"+ {l}" for l in added[:MAX_LINES]) or "(none)") +
                   "\nLines REMOVED:\n" + ("\n".join(f"- {l}" for l in removed[:MAX_LINES]) or "(none)"))
    from riocan_docs import find_relevant
    a = analyse_update(src["name"], item, change_text, offline=False, checker=checker_label,
                       find_passages=lambda q: find_relevant(q + " " + " ".join(added[:MAX_LINES]), top_k=4))
    a["revision"] = {"since": old_date, "added": added[:MAX_LINES], "removed": removed[:MAX_LINES]}
    storage.save_item(item, src, a)
    storage.save_page(src["url"], lines)  # saved only after a successful analysis, so a failed one is retried
    log(f"  {src['name']}: REVISED — {len(added)} line(s) added, {len(removed)} removed since {old_date}.")
    return 1
