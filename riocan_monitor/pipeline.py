"""Runs all checkers once: collect -> detect new -> analyse -> save.

Command line (used by the daily schedule):  python pipeline.py
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime

import re

import storage
from analyzer import analyse_update
from config import AI_WORKERS, DEFAULT_LAST_CHECK, DUPLICATE_SIMILARITY, MAX_NEW_PER_SOURCE, NEWS_DAYS, PERMIT_DAYS
from fetcher import (get_article_text, get_escribe_items, get_gc_news, get_google_news, get_ifrs_news, get_news_list,
                     get_newswire, recent)
from municipal import analyse_permit, fetch_permits, fetch_toronto_devapps, nearest_property, parse_address
from regions import detect_region, properties, region_label
from sources import CHECKERS, classify, load_sources
from tenant_watch import find_tenant, load_tenants


def _parse_date(text):
    for fmt in ("%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, fmt).date()
        except (TypeError, ValueError):
            pass
    return None


OFFICIAL_KINDS = ("html_list", "ifrs_json", "gc_news", "escribe", "toronto_devapps", "newswire", "wp_json")  # primary sources
GROWTH_WORDS = ["off-site lev", "levies", "interim tax", "tax levy", "transit-oriented", "lrt", "green line",
                "blanket rezoning", "growth infrastructure", "rezoning exemption"]
PLANNING_WORDS = ["zoning", "rezon", "official plan", "site plan", "subdivision", "land use", "development charge",
                  "property tax", "tax rate", "secondary plan", "community improvement", "transit", "parking"] + GROWTH_WORDS
CITY_WIDE_WORDS = ["development charge", "property tax", "tax rate", "comprehensive zoning", "new zoning by-law",
                   "official plan review", "official plan update", "city-wide", "city wide", "budget"] + GROWTH_WORDS
GENERIC = {"riocan", "centre", "center", "shopping", "plaza", "crossing", "marketplace", "square", "village", "mall",
           "place", "the", "and", "north", "south", "east", "west", "phase", "residential", "retail"}


def _escribe_filter(src, items):
    """Keep planning items on a street where RioCan owns property in that region, or city-wide rules/costs.
    Other agenda items (minutes, roll call, ...) are saved as seen without an AI call."""
    from workflow import _norm_addr
    streets = {}
    for p in properties():
        if p["region"] == src.get("region"):
            num, street, _ = parse_address(p["address"])
            m = re.match(r"[\d\-\s]*(.+)", _norm_addr(p["address"]))
            if m and len(m.group(1)) > 5:
                streets[m.group(1)] = p
    places = {}  # distinctive words of RioCan centre names in this region ("sage hill", "brentwood")
    for p in properties():
        if p["region"] == src.get("region") and not re.match(r"\d", p["name"]):
            nm = " ".join(w for w in re.findall(r"[a-z']+", p["name"].lower()) if w not in GENERIC)
            if len(nm) >= 6:
                places[nm] = p
    keep, rest = [], []
    for i in items:
        low = i["title"].lower() + " " + i.get("snippet", "").lower()
        if not any(w in low for w in PLANNING_WORDS):
            rest.append(i)
            continue
        hit = next((p for st, p in streets.items() if re.search(r"(?<![a-z])" + re.escape(st) + r"(?![a-z])",
                                                              _norm_addr(low))), None)
        area = next((p for nm, p in places.items() if re.search(r"(?<![a-z])" + re.escape(nm) + r"(?![a-z])", low)), None)
        if hit:
            i["facts"] = [f"The agenda item is on the same street as RioCan's {hit['name']} ({hit['address']}, "
                          f"{hit['city']}); check the street numbers for how close it is."]
            keep.append(i)
        elif area:  # e.g. "Land Use Amendment in Sage Hill" and RioCan's Sage Hill Crossing
            i["facts"] = [f"The agenda item names the area of RioCan's {area['name']} ({area['address']}, {area['city']}); "
                          "it is nearby but not necessarily at the property."]
            keep.append(i)
        elif any(w in low for w in CITY_WIDE_WORDS):
            from regions import aif_properties
            n_city = sum(1 for p in aif_properties() if p["city"] == src.get("city"))
            n_reg = sum(1 for p in properties() if p["region"] == src.get("region"))
            i["facts"] = [f"City-wide council item in {src.get('city')}, where RioCan owns {n_city} properties "
                          f"({n_reg} in its {src.get('region')} region)."]
            keep.append(i)
        else:
            rest.append(i)
    return keep, rest


def _evidence(src, item):
    """Extra RioCan facts for the model, depending on the checker (looked up by code)."""
    if item.get("facts"):
        return item["facts"]
    if src["checker"] == "regional":
        reg = src.get("region")
        names = [p["name"] for p in properties() if p["region"] == reg][:15]
        return [f"This search covers RioCan's {region_label(reg)}. Properties there include: {', '.join(names)}."]
    if src["checker"] == "peers":
        return ["The search covers RioCan's listed peers (competing landlords for tenants, sites and capital)."]
    return []


def _analyse_news(src, item, offline):
    """Analyse one item; on failure return None so the item is retried on the next run."""
    try:
        return _analyse_news_inner(src, item, offline)
    except Exception as e:
        print(f"    skipped one item ({type(e).__name__}: {str(e)[:120]})")
        return None


def _analyse_news_inner(src, item, offline):
    from riocan_docs import find_relevant
    if offline:
        # Saved analyses do not need article text. Keep Sample mode usable without a network.
        text = item.get("snippet") or ""
    elif src["kind"] in ("gc_news", "newswire"):  # official releases: the summary plus the full release
        text = item.get("snippet", "") + " " + get_article_text(item["url"], max_chars=4000)
    elif src["kind"] in ("html_list", "ifrs_json", "wp_json"):
        text = item.get("snippet") or get_article_text(item["url"])
    else:
        text = item.get("snippet") or ""
    a = analyse_update(src["name"], item, text, offline=offline, checker=CHECKERS[src["checker"]],
                       extra_facts=_evidence(src, item), find_passages=lambda q: find_relevant(q, top_k=4),
                       apply_place_rule=src["checker"] == "tenants")
    if item.get("tenant"):
        a["tenant"] = f"{item['tenant']['name']} (#{item['tenant']['rank']}, {item['tenant']['rent_pct']}% of rent)"
        a["matched_by"] = f"{item['brand']} ({item['matched_by']})"
    return a


def _drop_duplicates(src, items, offline, log):
    """Embeddings: if a new headline means the same as one already analysed (cosine >= threshold)
    AND it comes from a different outlet, save it as a duplicate instead of paying for another analysis."""
    if offline or not items:
        return items
    try:
        from embeddings import cosine, embed
        vecs = embed([i["title"] for i in items])
    except Exception as e:
        log(f"    (duplicate check skipped: {str(e)[:80]})")
        return items
    seen = storage.all_vectors()
    titles = storage.titles_by_url()
    keep = []
    for item, v in zip(items, vecs):
        best_url, best = None, 0.0
        for url, outlet, sv in seen:
            if outlet and outlet == item.get("outlet"):
                continue  # one outlet's separate announcements are different events
            s = cosine(v, sv)
            if s > best:
                best_url, best = url, s
        if best >= DUPLICATE_SIMILARITY and storage.same_numbers(item["title"], titles.get(best_url, "")):
            storage.save_item(item, src, {"duplicate_of": best_url, "similarity": round(best, 3),
                                          "headline": item["title"], "relevance_score": 0, "rubric": "duplicate"})
        else:
            keep.append(item)
        storage.save_vector(item["url"], item.get("outlet"), v)
        seen.append((item["url"], item.get("outlet"), v))
        titles[item["url"]] = item["title"]
    if len(keep) < len(items):
        log(f"    {len(items) - len(keep)} duplicate(s) of stories already analysed (embedding similarity).")
    return keep


def run_news_source(src, offline, last_check, log):
    known = storage.known_urls(src["id"])
    if src["kind"] in OFFICIAL_KINDS:  # official sources (primary)
        if offline and src["id"] != "cssb":
            log(f"  {src['name']}: Live mode only (skipped in Sample mode).")
            return 0
        if src["kind"] == "ifrs_json":
            items = get_ifrs_news(src["url"])
        elif src["kind"] == "wp_json":
            from fetcher import get_wp_posts
            items = get_wp_posts(src["url"])
        elif src["kind"] == "gc_news":
            items = get_gc_news(src["departments"], src.get("keywords"))
        elif src["kind"] == "escribe":
            items = get_escribe_items(src["url"])
        elif src["kind"] == "newswire":
            items = get_newswire(src["pages"])
        elif src["kind"] == "toronto_devapps":
            from datetime import date, timedelta
            items = fetch_toronto_devapps(src, str(date.today() - timedelta(days=src.get("days", 30))))
        else:
            from fetcher import get_official_list
            items, how = get_official_list(src, offline=offline)  # RSS first when the source has one
            if src.get("rss"):
                log(f"  {src['name']}: read from its {how}.")
        for i in items:
            i.update(outlet=src["name"], outlet_url=src["url"], is_primary=src.get("primary", False),
                     reliability=src.get("reliability", "High"))
        if not known:  # first run: items published before the "previous check" date count as already seen
            for i in items:
                if (_parse_date(i.get("date")) or last_check) < last_check:
                    storage.save_item(i, src)
            known = storage.known_urls(src["id"])
    else:
        if offline:
            log(f"  {src['name']}: Live mode only (skipped in Sample mode).")
            return 0
        days = src.get("days", NEWS_DAYS)
        items = recent(get_google_news(src["query"], days), days)
        for i in items:
            i["is_primary"], i["reliability"] = classify(i["outlet_url"])

    seen_anywhere = storage.known_urls()  # an article found by another search is not new again
    # same release reached by a different link (e.g. a source moved from its web page to its RSS feed): not new
    seen_titles = {t.lower() for u, t in storage.titles_by_url().items() if u in known}
    new = [i for i in items if i["url"] not in known and i["url"] not in seen_anywhere
           and i["title"].lower() not in seen_titles]
    if src["kind"] == "escribe":
        new, rest = _escribe_filter(src, new)
        for i in rest:
            storage.save_item(i, src)  # seen, not a planning item near RioCan
    for i in new:
        if i.get("region"):
            continue
        if src.get("region") and src["kind"] in ("escribe", "toronto_devapps"):
            i["region"] = src["region"]
            continue
        found = detect_region(f"{i['title']} {i.get('snippet', '')}")
        # a place named in the article wins over the search's region (e.g. a Vancouver story in the Montreal search)
        i["region"] = found if found != "National" else (src.get("region") or "National")
    if src.get("keywords") and src["kind"] != "gc_news":  # e.g. CSA publishes on many topics; keep climate/sustainability items only
        kept = []
        for i in new:
            if any(k in i["title"].lower() for k in src["keywords"]):
                kept.append(i)
            else:
                storage.save_item(i, src)  # seen, not relevant
        new = kept
    if src["checker"] == "tenants":  # keep only news that names a RioCan top-30 tenant or brand
        tenants = load_tenants()["tenants"]
        kept = []
        for i in new:
            t, brand, how = find_tenant(f"{i.get('company', '')} {i['title']} {i.get('snippet', '')}", tenants)
            if t:
                i.update(tenant=t, brand=brand, matched_by=how)
                kept.append(i)
            else:
                storage.save_item(i, src)  # seen, not relevant
        new = kept
    to_analyse, skipped = new[:MAX_NEW_PER_SOURCE], new[MAX_NEW_PER_SOURCE:]
    for i in skipped:
        storage.save_item(i, src)  # cost control: only the newest items are analysed each run
    to_analyse = _drop_duplicates(src, to_analyse, offline, log)
    with ThreadPoolExecutor(max_workers=AI_WORKERS) as pool:
        results = list(pool.map(lambda i: _analyse_news(src, i, offline), to_analyse))
    done = 0
    for i, a in zip(to_analyse, results):
        if a:
            storage.save_item(i, src, a)
            done += 1
    failed = f", {len(to_analyse) - done} failed (retried next run)" if done < len(to_analyse) else ""
    log(f"  {src['name']}: {len(items)} items, {len(new)} new, {done} analysed{failed}.")
    return done


def run_permit_source(src, offline, log):
    if offline:
        log(f"  {src['name']}: Live mode only (skipped in Sample mode).")
        return 0
    known = storage.known_urls(src["id"])
    permits = fetch_permits(src, PERMIT_DAYS)
    matched = changed = 0
    for p in permits:
        if p["permit_id"] in known:  # seen before: admit it again only if its status changed (an updated record)
            old = storage.get_analysis(p["permit_id"])
            if old and old.get("status") not in (None, "", "Permit") and p["status"] and old["status"] != p["status"]:
                prop, dist, how = nearest_property(p)
                if prop:
                    a = analyse_permit(p, prop, dist, how)
                    a["revision"] = {"since": old.get("status_seen", "last check"),
                                     "added": [f"Status: {p['status']}"], "removed": [f"Status: {old['status']}"]}
                    a["status_seen"] = date.today().isoformat()
                    item = {"url": p["permit_id"], "title": f"{p['work'] or p['type']} — {p['address']}",
                            "date": p["issued"] or p["applied"], "outlet": src["name"], "outlet_url": src["url"],
                            "is_primary": True, "reliability": "High", "region": prop["region"]}
                    storage.save_item(item, src, a)
                    changed += 1
            continue
        prop, dist, how = nearest_property(p)
        if not prop:
            continue
        item = {"url": p["permit_id"], "title": f"{p['work'] or p['type']} — {p['address']}",
                "date": p["issued"] or p["applied"], "outlet": src["name"], "outlet_url": src["url"],
                "is_primary": True, "reliability": "High", "region": prop["region"]}
        analysis = analyse_permit(p, prop, dist, how)
        analysis["status_seen"] = date.today().isoformat()
        if analysis["relevance_score"] < 1:  # routine work (interior, HVAC) or too far: not saved
            continue
        storage.save_item(item, src, analysis)
        matched += 1
    log(f"  {src['name']}: {len(permits)} permits in the last {PERMIT_DAYS} days, {matched} new near RioCan properties "
        f"(score 1+), {changed} with a changed status.")
    return matched + changed


def _backfill_vectors(log):
    """Give older analysed news a headline embedding too, so new duplicates of them can be recognised."""
    have = {u for u, _, _ in storage.all_vectors()}
    todo = [i for i in storage.analysed_items()
            if i["checker"] != "municipal" and i["url"] not in have and i["analysis"].get("rubric") != "duplicate"]
    if not todo:
        return
    try:
        from embeddings import embed
        for i, v in zip(todo, embed([i["title"] for i in todo])):
            storage.save_vector(i["url"], i["outlet"], v)
        log(f"Embedded {len(todo)} earlier headline(s) for duplicate detection.")
    except Exception as e:
        log(f"(could not embed earlier items: {str(e)[:80]})")


def run_checks(checkers=None, offline=False, last_check=DEFAULT_LAST_CHECK, log=print):
    total, checked, errors, status = 0, 0, 0, {}
    storage.rescore()  # apply the current scoring rules to items saved earlier
    if not offline:
        _backfill_vectors(log)
    # Specific checkers run first, so an article found by several searches is filed under the most specific one
    priority = ["tenants", "peers", "municipal", "planning", "regional", "esg", "policy", "industry"]
    for src in sorted(load_sources(), key=lambda s: priority.index(s["checker"])):
        if checkers and src["checker"] not in checkers:
            continue
        checked += 1
        try:
            if src["kind"] in ("toronto_permits", "socrata_permits"):
                n = run_permit_source(src, offline, log)
            elif src["kind"] == "page_watch":
                from revisions import check_page
                n = check_page(src, offline, log, CHECKERS[src["checker"]])
            else:
                n = run_news_source(src, offline, last_check, log)
            total += n
            status[src["id"]] = f"ok: {n} new or changed" if n else "ok: nothing new"
        except Exception as e:  # one broken source must not stop the others
            errors += 1
            status[src["id"]] = f"FAILED: {type(e).__name__}: {str(e)[:120]}"
            log(f"  {src['name']}: ERROR {type(e).__name__}: {str(e)[:200]}")
    log(f"Done: {total} new item(s) added.")
    storage.save_last_run({"time": datetime.now().strftime("%Y-%m-%d %H:%M"), "sources": checked,
                           "errors": errors, "new": total, "mode": "Sample" if offline else "Live",
                           "status": status})  # each source ok / nothing new / failed: a broken source never looks quiet
    return total


if __name__ == "__main__":
    run_checks()
