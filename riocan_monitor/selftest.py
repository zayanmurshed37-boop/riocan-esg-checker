"""Checks that every source can be reached (no AI calls except one tiny test).

Run:  python selftest.py   -> results printed and saved to data/selftest_log.txt
"""
import os
import traceback
from datetime import datetime

from config import HAS_API_KEY, NEWS_DAYS, PERMIT_DAYS
from fetcher import get_google_news, get_ifrs_news, get_news_list, get_page_lines
from municipal import fetch_permits, nearest_property
from sources import load_sources

lines = []


def log(msg):
    print(msg)
    lines.append(msg)


log(f"Self-test {datetime.now():%Y-%m-%d %H:%M}")
for src in load_sources():
    try:
        if src["kind"] == "page_watch":
            page = get_page_lines(src["url"])
            log(f"OK   {src['id']}: page read, {len(page)} lines. First: {page[0][:70] if page else '-'}")
        elif src["kind"] == "ifrs_json":
            items = get_ifrs_news(src["url"])
            log(f"OK   {src['id']}: {len(items)} sustainability items. First: {items[0]['title'][:70] if items else '-'} | {items[0]['date'] if items else ''}")
        elif src["kind"] == "wp_json":
            from fetcher import get_wp_posts
            items = get_wp_posts(src["url"])
            log(f"{'OK  ' if items else 'FAIL'} {src['id']}: {len(items)} items. First: {items[0]['title'][:70] if items else '-'} | {items[0]['date'] if items else ''}")
        elif src["kind"] == "html_list":
            from fetcher import get_official_list
            items, how = get_official_list(src)
            src = {**src, "id": f"{src['id']} ({how})"}
            log(f"OK   {src['id']}: {len(items)} items. First: {items[0]['title'][:70] if items else '-'} | {items[0]['date'] if items else ''}")
        elif src["kind"] in ("gc_news", "newswire", "escribe", "toronto_devapps"):
            from datetime import date, timedelta
            from fetcher import get_escribe_items, get_gc_news, get_newswire
            from municipal import fetch_toronto_devapps
            items = {"gc_news": lambda: get_gc_news(src["departments"], src.get("keywords")),
                     "newswire": lambda: get_newswire(src["pages"]),
                     "escribe": lambda: get_escribe_items(src["url"]),
                     "toronto_devapps": lambda: fetch_toronto_devapps(src, str(date.today() - timedelta(days=30)))}[src["kind"]]()
            log(f"OK   {src['id']}: {len(items)} items. First: {items[0]['title'][:70] if items else '-'} | {items[0]['date'] if items else ''}")
        elif src["kind"] == "google_news":
            items = get_google_news(src["query"], NEWS_DAYS)
            log(f"OK   {src['id']}: {len(items)} items. First: {items[0]['title'][:70] if items else '-'} ({items[0]['outlet'] if items else ''})")
        else:
            permits = fetch_permits(src, PERMIT_DAYS)
            near = [p for p in permits if nearest_property(p)[0]]
            sample = near[0] if near else (permits[0] if permits else None)
            log(f"OK   {src['id']}: {len(permits)} permits, {len(near)} near RioCan. Sample: "
                f"{(sample['address'] + ' | ' + sample['issued'] + ' | ' + sample['description'][:50]) if sample else '-'}")
    except Exception as e:
        log(f"FAIL {src['id']}: {type(e).__name__}: {str(e)[:300]}")
        lines.append(traceback.format_exc()[-800:])

from revisions import compare  # revision detection logic, tested offline
added, removed = compare(["Active: Amendments to CSDS 2", "Effective January 1, 2025"],
                         ["Completed: Amendments to CSDS 2", "Effective January 1, 2025"])
log(f"{'OK  ' if added == ['Completed: Amendments to CSDS 2'] and removed == ['Active: Amendments to CSDS 2'] else 'FAIL'} "
    f"Revision compare: added={added}, removed={removed}")

if HAS_API_KEY:
    try:
        from analyzer import _ask_ai
        r = _ask_ai('Return only this JSON: {"ok": true}')
        log(f"OK   AI (OpenRouter): {r}")
        from analyzer import analyse_update
        item = {"title": "CSSB proposes amendments to CSDS 2 greenhouse gas disclosures", "url": "test", "date": "2026-05-20"}
        a = analyse_update("CSSB", item, "The CSSB proposes to adopt ISSB amendments to IFRS S2 GHG disclosures, "
                           "effective January 1, 2028.", offline=False)
        log(f"OK   AI workflow (extract, facts, gate, score, checks): score {a['relevance_score']}/3, "
            f"gate={a['steps']['gate'].get('relevant')}, checks={a['steps']['checks']}")
        from config import EMBED_MODEL
        from embeddings import cosine, embed
        v = embed(["carbon emissions from tenants", "Scope 3 GHG emissions", "free outdoor skating"])
        log(f"OK   Embeddings ({EMBED_MODEL}, {len(v[0])} dimensions): similarity related={cosine(v[0], v[1]):.2f}, "
            f"unrelated={cosine(v[0], v[2]):.2f}")
        from riocan_docs import find_relevant
        top = find_relevant("Scope 3 emissions from tenants", top_k=2)
        log(f"OK   Hybrid search on RioCan report: pages {[p['page'] for p in top]} via {top[0]['retrieval'] if top else '-'}")
    except Exception as e:
        log(f"FAIL AI (OpenRouter): {str(e)[:300]}")
else:
    log("SKIP AI: no OPENROUTER_API_KEY in .env")

os.makedirs("data", exist_ok=True)
with open(os.path.join("data", "selftest_log.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("\nSaved data/selftest_log.txt")
