"""Memory: a small SQLite database of every item already seen (news and permits)."""
import json
import re
import os
import sqlite3
from datetime import datetime

from config import DB_PATH


def _connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.execute(
        """CREATE TABLE IF NOT EXISTS items_v2 (
               url TEXT PRIMARY KEY,   -- article link or permit id
               source_id TEXT, checker TEXT, region TEXT,
               title TEXT, date TEXT, outlet TEXT, outlet_url TEXT,
               is_primary INTEGER, reliability TEXT,
               first_seen TEXT,
               analysis TEXT           -- JSON result, empty = seen but not analysed (baseline)
           )"""
    )
    con.execute("CREATE TABLE IF NOT EXISTS vectors_v2 (url TEXT PRIMARY KEY, outlet TEXT, vec TEXT)")  # headline embeddings
    con.execute("CREATE TABLE IF NOT EXISTS pages_v2 (url TEXT PRIMARY KEY, lines TEXT, checked TEXT)")  # watched pages
    return con


def get_page(url):
    """Last saved copy of a watched page: (lines, date checked) or None."""
    with _connect() as con:
        row = con.execute("SELECT lines, checked FROM pages_v2 WHERE url=?", (url,)).fetchone()
    return (json.loads(row[0]), row[1]) if row else None


def save_page(url, lines):
    with _connect() as con:
        con.execute("INSERT OR REPLACE INTO pages_v2 VALUES (?, ?, ?)",
                    (url, json.dumps(lines), datetime.now().strftime("%Y-%m-%d %H:%M")))


def save_vector(url, outlet, vec):
    with _connect() as con:
        con.execute("INSERT OR REPLACE INTO vectors_v2 VALUES (?, ?, ?)",
                    (url, outlet or "", json.dumps([round(x, 5) for x in vec])))


def all_vectors():
    """[(url, outlet, vector)] for every news headline embedded so far."""
    with _connect() as con:
        return [(u, o, json.loads(v)) for u, o, v in con.execute("SELECT url, outlet, vec FROM vectors_v2")]


def known_urls(source_id=None):
    with _connect() as con:
        if source_id:
            rows = con.execute("SELECT url FROM items_v2 WHERE source_id=?", (source_id,))
        else:
            rows = con.execute("SELECT url FROM items_v2")
        return {r[0] for r in rows}


def save_item(item, src, analysis=None):
    with _connect() as con:
        con.execute(
            "INSERT OR REPLACE INTO items_v2 VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (item["url"], src["id"], src["checker"], item.get("region") or src.get("region") or "National",
             item["title"], item.get("date", ""), item.get("outlet", ""), item.get("outlet_url", ""),
             int(bool(item.get("is_primary"))), item.get("reliability", ""),
             datetime.now().strftime("%Y-%m-%d %H:%M"), json.dumps(analysis) if analysis else ""),
        )


def get_analysis(url):
    with _connect() as con:
        row = con.execute("SELECT analysis FROM items_v2 WHERE url=?", (url,)).fetchone()
    return json.loads(row[0]) if row and row[0] else None


def titles_by_url():
    with _connect() as con:
        return dict(con.execute("SELECT url, title FROM items_v2"))


def analysed_items():
    """All analysed items, newest first."""
    with _connect() as con:
        rows = con.execute("SELECT * FROM items_v2 WHERE analysis != '' ORDER BY first_seen DESC").fetchall()
        cols = [c[1] for c in con.execute("PRAGMA table_info(items_v2)")]
    out = []
    for r in rows:
        d = dict(zip(cols, r))
        d["analysis"] = json.loads(d["analysis"])
        out.append(d)
    return prefer_primary(out)


_PERIOD = re.compile(r"\b(?:q[1-4]|first|second|third|fourth|\d+(?:\.\d+)?%?)\b", re.I)


_QUARTERS = {"first", "second", "third", "fourth", "q1", "q2", "q3", "q4"}


def same_numbers(a, b):
    """'Q2 results' and 'Q3 results' read alike but are different events: headlines whose numbers or quarters
    differ are not duplicates."""
    na, nb = set(_PERIOD.findall(a.lower())), set(_PERIOD.findall(b.lower()))
    qa, qb = na & _QUARTERS, nb & _QUARTERS
    if qa and qb and qa != qb:
        return False
    return not (na and nb) or bool(na & nb)


def prefer_primary(items):
    """If a story was first found in the media (or via a Google News link) and the company or regulator's own release
    is a duplicate of it,
    show the official release as the source (link, Primary, High). The analysis stays the same.
    Each item gets "link" (what to open) and "also" (other outlets that reported the same story)."""
    dups = {}
    for i in items:
        if i["analysis"].get("rubric") == "duplicate":
            dups.setdefault(i["analysis"].get("duplicate_of"), []).append(i)
    titles = {i["url"]: i["title"] for i in items}
    dups = {u: [d for d in ds if same_numbers(d["title"], titles.get(u, ""))] for u, ds in dups.items()}
    for i in items:
        i["link"], i["also"] = i["url"], list(dups.get(i["url"], []))
        official = [d for d in i["also"] if d["is_primary"]]
        if official and (not i["is_primary"] or "news.google." in i["url"]):  # media copy or a Google News redirect
            o = official[0]
            i["also"] = [d for d in i["also"] if d is not o] + [{**i, "analysis": {"similarity": "original find"}}]
            i.update(link=o["url"], outlet=o["outlet"], outlet_url=o["outlet_url"], is_primary=True,
                     reliability=o["reliability"])
    return items


def reset():
    for path in (DB_PATH, LAST_RUN):
        if os.path.exists(path):
            os.remove(path)


def rescore():
    """Bring permits saved earlier to the current rules (no AI). News uses the AI workflow: see reanalyse.py."""
    from municipal import rescore_to_scale3
    with _connect() as con:
        rows = con.execute("SELECT url, title, analysis FROM items_v2 WHERE analysis != '' AND checker='municipal'").fetchall()
        for url, title, text in rows:
            a = json.loads(text)
            if rescore_to_scale3(a, title):
                con.execute("UPDATE items_v2 SET analysis=? WHERE url=?", (json.dumps(a), url))


LAST_RUN = os.path.join(os.path.dirname(DB_PATH), "last_run.json")


def save_last_run(info):
    with open(LAST_RUN, "w", encoding="utf-8") as f:
        json.dump(info, f)


def last_run():
    """{time, sources, errors, new, mode} of the latest 'Run checks', or None."""
    try:
        with open(LAST_RUN, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None
