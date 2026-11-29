"""Re-analyse saved news with the current agentic workflow (after the scoring method changed).

Also rebuilds the Sample-mode answers (sample_data/cached_analyses.json) for the saved CSSB page.
Run:  python reanalyse.py   (or double-click reanalyse.bat)  -> log in data/reanalyse_log.txt
Uses about 3 AI calls per item (a few cents for ~170 items).
"""
import json
import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

load_dotenv()
from analyzer import _ask_ai  # noqa: E402
from config import AI_WORKERS, DB_PATH, SAMPLE_DIR  # noqa: E402
from fetcher import get_article_text  # noqa: E402
from riocan_docs import find_relevant  # noqa: E402
from sources import CHECKERS, load_sources  # noqa: E402
from workflow import assess  # noqa: E402

log_lines = []


def log(msg):
    print(msg)
    log_lines.append(msg)


SRC = {s["id"]: s for s in load_sources(enabled_only=False)}


def run(record, checker, tenants_rule=False):
    return assess(record, _ask_ai, find_passages=lambda q: find_relevant(q, top_k=4), checker=checker,
                  apply_place_rule=tenants_rule)


def redo(row):
    url, source_id, checker, title, date, outlet, old = row
    src = SRC.get(source_id, {})
    text = old.get("source_text") or ""
    if not text and src.get("kind") in ("html_list", "ifrs_json"):
        text = get_article_text(url)
    if not text and old.get("revision"):
        r = old["revision"]
        text = "This official page was REVISED. Lines ADDED: " + " | ".join(r["added"]) + \
               ". Lines REMOVED: " + " | ".join(r["removed"])
    try:
        a = run({"title": title, "text": text, "source": src.get("name", outlet), "outlet": outlet, "date": date},
                CHECKERS.get(checker, checker), tenants_rule=checker == "tenants")
    except Exception as e:
        return url, None, f"{type(e).__name__}: {str(e)[:100]}"
    for k in ("tenant", "matched_by", "revision"):  # keep what code found earlier
        if old.get(k):
            a[k] = old[k]
    return url, a, None


def main():
    con = sqlite3.connect(DB_PATH)
    rows = []
    for url, sid, ck, title, date, outlet, an in con.execute(
            "SELECT url, source_id, checker, title, date, outlet, analysis FROM items_v2 "
            "WHERE analysis != '' AND checker != 'municipal'"):
        a = json.loads(an)
        if a.get("rubric") not in ("duplicate", "rel3"):
            rows.append((url, sid, ck, title, date, outlet, a))
    log(f"{len(rows)} saved news item(s) to re-analyse with the agentic workflow.")
    done = failed = 0
    with ThreadPoolExecutor(max_workers=AI_WORKERS) as pool:
        for url, a, err in pool.map(redo, rows):
            if a:
                con.execute("UPDATE items_v2 SET analysis=? WHERE url=?", (json.dumps(a), url))
                con.commit()
                done += 1
            else:
                failed += 1
                log(f"  failed: {url[:80]} ({err})")
    log(f"Re-analysed {done}, failed {failed} (failed ones keep the old analysis; run again to retry).")

    # Sample mode answers for the saved CSSB page
    with open(os.path.join(SAMPLE_DIR, "cssb_snapshot.json"), encoding="utf-8") as f:
        snap = json.load(f)
    cached = {}
    for it in snap:
        try:
            cached[it["url"]] = run({"title": it["title"], "text": get_article_text(it["url"]), "source": SRC["cssb"]["name"],
                                     "outlet": SRC["cssb"]["name"], "date": it["date"]}, CHECKERS["esg"])
        except Exception as e:
            log(f"  sample failed: {it['title'][:60]} ({e})")
    if cached:
        with open(os.path.join(SAMPLE_DIR, "cached_analyses.json"), "w", encoding="utf-8") as f:
            json.dump(cached, f, indent=1, ensure_ascii=False)
        log(f"Rebuilt Sample-mode answers for {len(cached)} CSSB item(s).")
    with open(os.path.join("data", "reanalyse_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines))


if __name__ == "__main__":
    main()
