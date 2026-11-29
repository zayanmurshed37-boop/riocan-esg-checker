"""Daily digest: a short summary of the most relevant new items.

Always saves an HTML file in data/digests/. Sends it by email only if SMTP settings and
approved recipients (DIGEST_TO) are set in .env.
Command line:  python digest.py
"""
import os
import smtplib
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from html import escape

import storage
from regions import region_label
from sources import CHECKERS

MIN_SCORE = 2  # alerts (RioCan's 0-3 scale)
MAX_PERMITS = 10  # permit alerts shown in the digest


RED, INK, GREY, LINE = "#D6001C", "#323232", "#6b6b6b", "#e6e6e6"
PILL = {3: "#D6001C", 2: "#E8590C", 1: "#C99700"}


def _date(d):
    try:
        return datetime.strptime(d, "%B %d, %Y").strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return (d or "")[:10]


def _short(text, n=320):
    text = text or ""
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def _score(i):
    if i["analysis"].get("rubric") == "news":  # old 0-5 method, not comparable
        return 0
    return int(i["analysis"].get("relevance_score", 0))


def _pill(sc):
    return (f"<span style='display:inline-block;min-width:34px;text-align:center;border-radius:10px;padding:1px 7px;"
            f"background:{PILL.get(sc, '#999')};color:#fff;font-size:12px;font-weight:700'>{sc}/3</span>")


def _news_card(i):
    a = i["analysis"]
    src = "Primary" if i["is_primary"] else "Secondary"
    conf = "Confirmed" if a.get("confirmed", i["is_primary"]) else "Not yet confirmed"
    meta = " · ".join(x for x in [CHECKERS.get(i["checker"], i["checker"]), i["region"], _date(i["date"]),
                                  f"{src} ({i['reliability'] or 'n/a'})", conf, a.get("tenant", "")] if x)
    rev = ""
    if a.get("revision"):
        r = a["revision"]
        lines = [f"+ {escape(x)}" for x in r["added"][:3]] + [f"&minus; {escape(x)}" for x in r["removed"][:3]]
        rev = (f"<div style='margin:6px 0;padding:6px 10px;background:#fff4f5;border-left:3px solid {RED};font-size:13px'>"
               f"<b>Revised page</b> (vs. copy of {escape(r['since'])})<br>{'<br>'.join(lines)}</div>")
    return (f"<tr><td style='padding:12px 0;border-bottom:1px solid {LINE}'>"
            f"{_pill(_score(i))} <a href='{escape(i.get('link', i['url']).split('#revised-')[0])}' style='color:{INK};font-weight:700;"
            f"text-decoration:none;font-size:15px'>{escape(a.get('headline', i['title']))}</a>"
            f"<div style='color:{GREY};font-size:12px;margin:3px 0 6px'>{escape(meta)}</div>{rev}"
            f"<div style='font-size:14px'><b>Why it matters:</b> {escape(_short(a.get('why_it_matters')))}</div>"
            f"<div style='font-size:14px;margin-top:3px'><b>Next step:</b> {escape(_short(a.get('next_step'), 220))}</div>"
            f"</td></tr>")


def _section(title, body):
    return (f"<tr><td style='padding:18px 0 4px;font-size:13px;font-weight:700;color:{RED};"
            f"border-bottom:2px solid {RED}'>{escape(title)}</td></tr>{body}")


def build_digest(hours=24, min_score=MIN_SCORE):
    now = datetime.now()
    since = (now - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M")
    items = [i for i in storage.analysed_items() if i["analysis"].get("rubric") != "duplicate"]
    fresh = [i for i in items if i["first_seen"] >= since]
    news = sorted([i for i in fresh if i["checker"] != "municipal" and _score(i) >= min_score],
                  key=lambda i: (_score(i), _date(i["date"])), reverse=True)
    permits = sorted([i for i in fresh if i["checker"] == "municipal" and _score(i) >= MIN_SCORE],
                     key=_score, reverse=True)[:MAX_PERMITS]
    fallback = ""
    if not news and not permits:  # quiet day: remind the reader of the top open items of the week
        week = (now - timedelta(days=7)).strftime("%Y-%m-%d %H:%M")
        top = sorted([i for i in items if i["checker"] != "municipal" and _score(i) >= MIN_SCORE and i["first_seen"] >= week],
                     key=lambda i: (_score(i), _date(i["date"])), reverse=True)[:5]
        fallback = _section("Nothing new today — top alerts from the last 7 days", "".join(_news_card(i) for i in top)
                            or f"<tr><td style='padding:10px 0;color:{GREY}'>No alerts this week.</td></tr>")

    revised = [i for i in news if i["analysis"].get("revision")]
    sections = ""
    if revised:
        sections += _section("📝 Revised official documents", "".join(_news_card(i) for i in revised))
    for ck, label in CHECKERS.items():
        group = [i for i in news if i["checker"] == ck and not i["analysis"].get("revision")]
        if group and ck != "municipal":
            sections += _section(label, "".join(_news_card(i) for i in group))
    if permits:
        rows = "".join(
            f"<tr><td style='padding:6px 0;border-bottom:1px solid {LINE};font-size:13px'>{_pill(_score(i))} "
            f"{escape(i['title'])} <span style='color:{GREY}'>· near {escape(str(i['analysis'].get('property', '')))} "
            f"(~{i['analysis'].get('distance_m', '?')} m) · {escape(_date(i['date']))}</span></td></tr>" for i in permits)
        sections += _section(f"🏗️ Building permits near RioCan properties (alerts, top {MAX_PERMITS})", rows)

    stat = lambda n, label: (f"<td style='padding:10px 14px;background:#f6f6f6;border-radius:6px;width:33%'>"
                             f"<div style='font-size:22px;font-weight:700;color:{INK}'>{n}</div>"
                             f"<div style='font-size:12px;color:{GREY}'>{label}</div></td>")
    html = (f"<div style='font-family:Arial,Helvetica,sans-serif;color:{INK};background:#ffffff'>"
            f"<table role='presentation' width='100%' style='max-width:680px;margin:0 auto;border-collapse:collapse'>"
            f"<tr><td style='background:{RED};color:#fff;padding:16px 20px'>"
            f"<div style='font-size:20px;font-weight:700'>RioCan Intelligence Digest</div>"
            f"<div style='font-size:13px;opacity:.9'>{now:%A, %B %d, %Y} · new since {since}</div></td></tr>"
            f"<tr><td style='padding:14px 20px'><table role='presentation' width='100%' style='border-collapse:separate;border-spacing:8px 0'><tr>"
            f"{stat(len(news), 'news alerts (2–3)')}{stat(len(revised), 'revised official pages')}"
            f"{stat(len(permits), 'permit alerts near RioCan')}</tr></table></td></tr>"
            f"<tr><td style='padding:0 20px'><table role='presentation' width='100%' style='border-collapse:collapse'>"
            f"{sections}{fallback}</table></td></tr>"
            f"<tr><td style='padding:18px 20px;color:{GREY};font-size:12px'>Relevance 0–3 uses RioCan's definition (2–3 = alert). "
            f"Secondary sources should be checked against the original. UTSC MGOC50 student project — not an official RioCan tool."
            f"</td></tr></table></div>")
    os.makedirs(os.path.join("data", "digests"), exist_ok=True)
    path = os.path.join("data", "digests", f"digest_{now:%Y-%m-%d}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset='utf-8'><title>RioCan Intelligence Digest</title>" + html)
    return path, html, len(news) + len(permits)


def send_digest(html):
    """Email the digest to the approved recipients in DIGEST_TO, if SMTP is configured. Returns a status message."""
    host, to = os.getenv("SMTP_HOST"), os.getenv("DIGEST_TO")
    if not host or not to:
        return "Email not configured (set SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD and DIGEST_TO in .env)."
    msg = MIMEText(html, "html")
    msg["Subject"] = f"RioCan Intelligence Digest — {datetime.now():%b %d, %Y}"
    msg["From"] = os.getenv("SMTP_USER", "")
    msg["To"] = to
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        s.login(os.getenv("SMTP_USER", ""), os.getenv("SMTP_PASSWORD", ""))
        s.sendmail(msg["From"], [x.strip() for x in to.split(",")], msg.as_string())
    return f"Digest emailed to {to}."


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    path, html, n = build_digest()
    print(f"Saved {path} ({n} items).")
    print(send_digest(html))
