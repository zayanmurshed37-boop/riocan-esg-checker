"""Step 1 - Data collection.

Kinds of news source:
- html_list   : an official news page (CSSB, CSA); headlines are read from the page
- ifrs_json   : the IFRS Foundation / ISSB news feed
- page_watch  : an official page checked for revisions (see revisions.py)
- gc_news     : Government of Canada news API (Atom feed), filtered to chosen departments
- escribe     : council / planning committee agendas published with eSCRIBE (Mississauga, Ottawa, Calgary)
- google_news : a Google News RSS search, one query per source (titles, dates, original outlet)
Permits and Toronto development applications (open data) live in municipal.py.

Politeness: at most one request per POLITE_SECONDS to the same server (config.py).
"""
import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urljoin, urlparse

import requests
from bs4 import BeautifulSoup

import config
from config import SAMPLE_DIR

HEADERS = {"User-Agent": "Mozilla/5.0 (RioCan student monitoring project)"}
DATE_RE = re.compile(
    r"(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|"
    r"Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2},\s+\d{4}"
)

_last_call, _host_locks, _locks_lock = {}, {}, threading.Lock()


def polite_wait(url):
    """Wait so that the same server gets at most one request every config.POLITE_SECONDS seconds."""
    host = urlparse(url).netloc
    with _locks_lock:
        lock = _host_locks.setdefault(host, threading.Lock())
    with lock:
        wait = _last_call.get(host, 0) + config.POLITE_SECONDS - time.time()
        if wait > 0:
            time.sleep(wait)
        _last_call[host] = time.time()


def _download(url, method="GET", binary=False, **kw):
    polite_wait(url)
    try:
        resp = requests.request(method, url, headers=HEADERS, timeout=30, **kw)
    except (requests.exceptions.SSLError, requests.exceptions.ConnectionError, requests.exceptions.Timeout):
        polite_wait(url)  # retries count against the same per-host request limit
        resp = requests.request(method, url, headers=HEADERS, timeout=30, **kw)
    if resp.status_code == 429:  # too many requests: wait and try once more
        time.sleep(60)
        resp = requests.request(method, url, headers=HEADERS, timeout=30, **kw)
    resp.raise_for_status()
    return resp.content if binary else resp.text


def _clean_soup(html):
    """Remove menus, headers, footers and scripts so only the main content is left."""
    soup = BeautifulSoup(html, "html.parser")
    # (not "form": some sites, e.g. frascanada.ca, wrap the whole page in one <form>)
    for tag in soup(["script", "style", "nav", "header", "footer", "noscript"]):
        tag.decompose()
    return soup.find("main") or soup.body or soup


# ---------- html_list (official news pages) ----------
def parse_news_list(html, base_url):
    """Return a list of {title, url, date} found on a news listing page (newest first)."""
    main = _clean_soup(html)
    items, seen = [], set()
    for a in main.find_all("a", href=True):
        title = " ".join(a.get_text(" ", strip=True).split())
        href = a["href"]
        # News headlines are long links; short ones are buttons/paging ("Next", "2", ...)
        if len(title) < 30 or href.startswith(("#", "mailto:", "javascript:")):
            continue
        url = urljoin(base_url, href)
        if url in seen or "page=" in url:
            continue
        seen.add(url)
        prev_date = a.find_previous(string=DATE_RE)  # the date is printed just above the headline
        date = DATE_RE.search(prev_date).group(0) if prev_date else ""
        items.append({"title": title, "url": url, "date": date})
    return items


def get_news_list(url, offline=False, link_contains=None):
    if offline:  # saved copy of the real CSSB page (Nov 4, 2026)
        with open(os.path.join(SAMPLE_DIR, "cssb_snapshot.json"), encoding="utf-8") as f:
            return json.load(f)
    items = parse_news_list(_download(url), url)
    if link_contains:  # keep only real news links (drops menu/sidebar links)
        items = [i for i in items if link_contains in i["url"]]
    return items


def get_rss(url):
    """Items of an RSS (or Atom) feed: title, link, date (YYYY-MM-DD) and summary."""
    import xml.etree.ElementTree as ET
    from email.utils import parsedate_to_datetime
    root = ET.fromstring(_download(url).encode("utf-8"))
    items = []
    for e in root.iter():
        tag = e.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        get = lambda name: next((c for c in e if c.tag.split("}")[-1] == name), None)  # noqa: E731
        title, link = get("title"), get("link")
        url = (link.text or link.get("href") or "").strip() if link is not None else ""
        raw = next((get(n).text for n in ("pubDate", "published", "updated", "date") if get(n) is not None), "") or ""
        try:
            day = parsedate_to_datetime(raw).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            day = raw[:10]
        summ = get("description") if get("description") is not None else get("summary")
        text = BeautifulSoup(summ.text or "", "html.parser").get_text(" ") if summ is not None else ""
        if url and title is not None:
            items.append({"title": " ".join((title.text or "").split()), "url": url, "date": day,
                          "snippet": " ".join(text.split())[:900]})
    return items


def get_official_list(src, offline=False):
    """An official news list: its RSS feed when the source has one (preferred), otherwise its web page.
    Returns (items, how) where how is 'RSS' or 'web page'."""
    if src.get("rss") and not offline:
        try:
            items = get_rss(src["rss"])
            if items:
                return items, "RSS"
        except Exception:
            pass  # feed down or moved: fall back to the web page
    return get_news_list(src["url"], offline=offline, link_contains=src.get("link_contains")), "web page"


def get_ifrs_news(url):
    """IFRS Foundation news (ISSB). The page loads its list from this JSON feed; keep sustainability items only."""
    items = []
    for r in json.loads(_download(url)).get("resultList", []):
        if not r.get("focusFilters", {}).get("sustainabilityFilter"):
            continue
        try:
            date = datetime.strptime(r.get("date", ""), "%d %b %Y").strftime("%Y-%m-%d")
        except ValueError:
            date = ""
        path = r["uri"].replace("/content/ifrs/home", "")
        items.append({"title": r.get("description") or r.get("title", ""), "url": f"https://www.ifrs.org{path}/",
                      "date": date})
    return items


def get_wp_posts(url, types=("posts", "insights", "news")):
    """WordPress sites list their posts as JSON at /wp-json/wp/v2/<type> (Technical Implementation 1.3).
    url = the site's root. Tries the usual post types and returns the newest items: title, link, date, summary."""
    import html as _html
    for t in types:
        try:
            rows = json.loads(_download(f"{url.rstrip('/')}/wp-json/wp/v2/{t}?per_page=20&orderby=date"))
        except Exception:
            continue
        if isinstance(rows, list) and rows:
            clean = lambda x: " ".join(BeautifulSoup(_html.unescape(x or ""), "html.parser").get_text(" ").split())  # noqa: E731
            return [{"title": clean(r.get("title", {}).get("rendered")), "url": r.get("link", ""),
                     "date": (r.get("date") or "")[:10], "snippet": clean(r.get("excerpt", {}).get("rendered"))[:900]}
                    for r in rows if r.get("link")]
    return []


def get_page_lines(url):
    """Readable lines of an official web page (used to detect revisions). Very short lines are ignored."""
    main = _clean_soup(_download(url))
    lines = [" ".join(line.split()) for line in main.get_text("\n", strip=True).split("\n")]
    return [line for line in lines if len(line) >= 25]


def get_article_text(url, max_chars=6000, focus=""):
    """Download one article and return its readable text (shortened)."""
    try:
        if urlparse(url).path.lower().endswith(".pdf"):
            from io import BytesIO
            from pypdf import PdfReader

            payload = _download(url, binary=True)
            if len(payload) > 25_000_000:
                raise ValueError("PDF exceeds the 25 MB guidance limit")
            reader = PdfReader(BytesIO(payload))
            pieces, length = [], 0
            for page_number, page in enumerate(reader.pages, start=1):
                excerpt = " ".join((page.extract_text() or "").split())
                if excerpt:
                    pieces.append((page_number, excerpt))
                    length += len(excerpt)
                if not focus and length >= max_chars:
                    break
            if focus:
                candidates = []
                for position, (page_number, excerpt) in enumerate(pieces):
                    index = excerpt.casefold().find(focus.casefold())
                    if index >= 0:
                        nearby = excerpt[index:index + 350].casefold()
                        score = (2 if "summary:" in nearby else 0) + (1 if page_number > 1 else 0)
                        candidates.append((score, position, index))
                if not candidates:
                    raise ValueError(f"PDF focus section was not found: {focus}")
                _, position, index = max(candidates)
                page_number, excerpt = pieces[position]
                prior_bullet = excerpt.rfind("•", max(0, index - 120), index)
                start = prior_bullet + 1 if prior_bullet >= 0 else index
                selected = f"[PDF page {page_number}] {excerpt[start:]}"
                for next_number, next_excerpt in pieces[position + 1:]:
                    if len(selected) >= min(max_chars, 8000):
                        break
                    selected += f" [PDF page {next_number}] {next_excerpt}"
                first_summary = selected.find(" Summary:")
                if first_summary >= 0:
                    next_summary = selected.find(" Summary:", first_summary + len(" Summary:"))
                    if next_summary >= 0:
                        current_section = selected[:next_summary]
                        last_sentence = current_section.rfind(".")
                        selected = (current_section[:last_sentence + 1]
                                    if 0 <= next_summary - last_sentence <= 150 else current_section)
                else:
                    next_bullet = selected.find(" • ")
                    if next_bullet >= 0:
                        selected = selected[:next_bullet]
                    if prior_bullet >= 0:
                        context = pieces[0][1].split(" • ", 1)[0][:600]
                        selected = f"[PDF document context] {context} [Selected section] {selected}"
                return selected[:min(max_chars, 8000)]
            text = " ".join(f"[PDF page {number}] {excerpt}" for number, excerpt in pieces)
            return text[:max_chars]
        main = _clean_soup(_download(url))
        return " ".join(main.get_text(" ", strip=True).split())[:max_chars]
    except Exception as e:  # some links may be PDFs or blocked pages
        return f"(Could not read article text: {e})"


# ---------- gc_news (Government of Canada news API) ----------
GC_NEWS_URL = "https://api.io.canada.ca/io-server/gc/news/en/v2?sort=publishedDate&orderBy=desc&pick=200&format=atom"


def get_gc_news(departments, keywords=None, url=GC_NEWS_URL):
    """Latest federal news (about two weeks), kept only for the chosen departments; media advisories are skipped."""
    ns = {"a": "http://www.w3.org/2005/Atom"}
    items = []
    for e in ET.fromstring(_download(url)).findall("a:entry", ns):
        dept = e.findtext("a:author/a:name", "", ns)
        cats = [c.get("term", "") for c in e.findall("a:category", ns)]
        title = (e.findtext("a:title", "", ns) or "").strip()
        summary = BeautifulSoup(e.findtext("a:summary", "", ns) or "", "html.parser").get_text(" ", strip=True)
        if dept not in departments or "media advisories" in cats:
            continue
        if keywords and not any(k in f"{title} {summary}".lower() for k in keywords):
            continue
        link = e.find("a:link", ns)
        items.append({"title": title, "url": link.get("href") if link is not None else e.findtext("a:id", "", ns),
                      "date": (e.findtext("a:updated", "", ns) or "")[:10], "snippet": f"{dept}: {summary}"[:800]})
    return items


# ---------- newswire (tenants' own press releases on Cision newswire.ca) ----------
def get_newswire(pages):
    """Press releases from each company's newswire.ca page. pages = [{"company", "url"}]. Newest first."""
    items = []
    for pg in pages:
        soup = BeautifulSoup(_download(pg["url"]), "html.parser")
        for a in soup.select("a.newsreleaseconsolidatelink"):
            h3 = a.find("h3")
            if not h3:
                continue
            small = h3.find("small")
            date_txt = small.get_text(" ", strip=True) if small else ""
            if small:
                small.extract()
            m = DATE_RE.search(date_txt)
            try:
                date = datetime.strptime(m.group(0).replace(".", ""), "%b %d, %Y").strftime("%Y-%m-%d") if m else ""
            except ValueError:
                date = ""
            p = a.find("p")
            items.append({"title": " ".join(h3.get_text(" ", strip=True).split()), "url": urljoin(pg["url"], a["href"]),
                          "date": date, "company": pg["company"],
                          "snippet": f"{pg['company']} press release. " + (p.get_text(" ", strip=True) if p else "")})
    return items


# ---------- escribe (council and committee agendas) ----------
def get_escribe_items(base, days_back=21, days_ahead=14, meetings=r"council|planning"):
    """Agenda items of recent and upcoming council / planning meetings: [{title, url, date, snippet, meeting}]."""
    today = datetime.now().date()
    cal = json.loads(_download(f"{base}/MeetingsCalendarView.aspx/GetCalendarMeetings", method="POST", json={
        "calendarStartDate": str(today - timedelta(days=days_back)),
        "calendarEndDate": str(today + timedelta(days=days_ahead))}))["d"]
    items = []
    for m in cal:
        if not re.search(meetings, m.get("MeetingName", ""), re.I) or "cancel" in m["MeetingName"].lower():
            continue
        agenda = next((l["Url"] for l in m.get("MeetingDocumentLink") or []
                       if l.get("Format") == "HTML" and l.get("Type") in ("Agenda", "Merged")), None)
        if not agenda:
            continue
        day = m["StartDate"][:10].replace("/", "-")
        soup = BeautifulSoup(_download(urljoin(base + "/", agenda.lstrip("/"))), "html.parser")
        for it in soup.select(".AgendaItem"):
            t = it.select_one(".AgendaItemTitle")
            if not t:
                continue
            title = " ".join(t.get_text(" ", strip=True).split())
            num = it.select_one(".AgendaItemCounter")
            desc = it.select_one(".AgendaItemDescription")
            items.append({"title": title, "date": day, "meeting": m["MeetingName"],
                          "url": f"{base}/Meeting.aspx?Id={m['ID']}&Agenda=Agenda&lang=English#item-"
                                 f"{num.get_text(strip=True) if num else len(items)}",
                          "snippet": (f"{m['MeetingName']}, {day}, agenda item {num.get_text(strip=True) if num else ''}: "
                                      f"{title}. " + (" ".join(desc.get_text(" ", strip=True).split()) if desc else ""))[:800]})
    return items


# ---------- google_news (RSS search) ----------
def google_news_url(query, days):
    q = quote_plus(f"{query} when:{days}d")
    return f"https://news.google.com/rss/search?q={q}&hl=en-CA&gl=CA&ceid=CA:en"


def parse_google_news(xml_text):
    """Return [{title, url, date, outlet, outlet_url, snippet}] from a Google News RSS feed."""
    items = []
    root = ET.fromstring(xml_text)
    for it in root.iter("item"):
        source = it.find("source")
        outlet = source.text.strip() if source is not None and source.text else ""
        outlet_url = source.get("url", "") if source is not None else ""
        title = (it.findtext("title") or "").strip()
        if outlet and title.endswith(" - " + outlet):  # Google appends " - Outlet" to titles
            title = title[: -len(outlet) - 3]
        try:
            date = parsedate_to_datetime(it.findtext("pubDate")).strftime("%Y-%m-%d")
        except (TypeError, ValueError):
            date = ""
        snippet = BeautifulSoup(it.findtext("description") or "", "html.parser").get_text(" ", strip=True)
        items.append({"title": title, "url": (it.findtext("link") or "").strip(), "date": date,
                      "outlet": outlet, "outlet_url": outlet_url, "snippet": snippet[:500]})
    return items


def get_google_news(query, days=14):
    items = parse_google_news(_download(google_news_url(query, days)))
    if not items:  # Google News sometimes returns an empty feed for long queries; retry once without the date filter
        q = quote_plus(query)
        items = recent(parse_google_news(_download(
            f"https://news.google.com/rss/search?q={q}&hl=en-CA&gl=CA&ceid=CA:en")), days)
    return items


def recent(items, days):
    """Keep items dated within the last `days` days (items without a date are kept)."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    return [i for i in items if not i.get("date") or i["date"] >= cutoff]
