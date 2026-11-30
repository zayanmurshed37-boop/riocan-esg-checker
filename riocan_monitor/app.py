"""Dashboard.  Start with:  streamlit run app.py   (or double-click run.bat)"""
from collections import Counter
from ui import apply_styles, page_header, finding_banner
from datetime import datetime

import streamlit as st

import storage
from config import DEFAULT_LAST_CHECK, HAS_API_KEY, RIOCAN_DOCS
from digest import MIN_SCORE, build_digest, send_digest
from analyzer import sample_gap_check
from evidence_audit import audit_references, baseline_references
from gap_checker import last_gap_check, run_gap_check, saved_live_snapshot, search_public_evidence
from guidance_checker import (REVIEW_STATUSES, compare_monitored_update, demo_comparison,
                              get_review, monitored_guidance, save_review)
from municipal import PERMIT_RULES
from pipeline import run_checks
from regions import REGION_WEIGHT, properties, region_label
from relevance import ALERT, MAX_SCORE, NOT_RELEVANT, SCALE, WAYS
from sources import CHECKERS, load_sources
from tenant_watch import load_tenants

st.set_page_config(page_title="RioCan Intelligence Monitor", layout="wide")

apply_styles()

# ---------- Workspace navigation ----------
st.sidebar.markdown('<div class="rc-brand">RioCan</div><div class="rc-brand-sub">Intelligence monitor</div>', unsafe_allow_html=True)
pages = {
    "ESG review": "Compare environmental guidance with RioCan’s public disclosures.",
    "Updates": "Prioritize developments that may affect RioCan’s portfolio and operations.",
    "Municipal activity": "Review building activity near RioCan properties.",
    "Portfolio": "Explore the properties, tenants and public documents behind the research.",
    "Digest": "Prepare a concise briefing of priority updates and nearby activity.",
    "Validation": "Review recorded performance, evaluation methods and known limitations.",
}
page = st.sidebar.radio("Workspace", list(pages), key="workspace", label_visibility="collapsed")
st.sidebar.divider()
mode = st.sidebar.selectbox("Data mode", ["Sample (offline, pre-computed)", "Live (fetch sources + AI)"],
                           key="data_mode", help="Sample replays saved examples without downloads or AI calls. Live checks fetch public sources.")
offline = mode.startswith("Sample")
if not offline and not HAS_API_KEY:
    st.sidebar.warning("Add your OpenRouter key to use fresh AI comparisons. Municipal permits do not need a key.")
with st.sidebar.expander("Update settings"):
    chosen_checkers = st.multiselect("Checkers to run", list(CHECKERS), default=list(CHECKERS),
                                     format_func=lambda k: CHECKERS[k])
    last_check = st.date_input("First-run news cutoff", DEFAULT_LAST_CHECK,
                              help="CSSB articles before this date are treated as already seen on the first run.")
if st.sidebar.button("Run checks now", type="primary", width="stretch", icon=":material/refresh:"):
    with st.sidebar.status("Checking sources...", expanded=False) as status:
        run_checks(chosen_checkers, offline=offline, last_check=last_check, log=st.write)
        status.update(label="Source check complete", state="complete")
_status = (storage.last_run() or {}).get("status", {})
with st.sidebar.expander(f"Source health · {len(load_sources())} sources"):
    last_run_mode = (storage.last_run() or {}).get("mode")
    st.caption("Sample runs replay saved items and skip live sources. Unchecked sources are not confirmed healthy.")
    for source in load_sources(enabled_only=False):
        state = _status.get(source["id"], "")
        label = "Failed" if state.startswith("FAILED") else "Sample run" if state and last_run_mode == "Sample" else "Checked" if state else "Not checked"
        flag = "" if source.get("enabled") else f" · {source.get('disabled_label', 'planned')}"
        st.write(f"{source['name']} · {label}{flag}")
        if state:
            st.caption(state)
with st.sidebar.expander("Local data controls"):
    st.caption("Clears saved news and source-check memory on this computer.")
    if st.button("Reset memory"):
        storage.reset()
        st.session_state.pop("gap", None)
        st.rerun()
st.sidebar.divider()
st.sidebar.caption("UTSC MGOC50 student project. Public-data research screen; not an official RioCan system.")
page_header(page, pages[page], offline, storage.last_run())

storage.rescore()  # current scoring rules apply to older items too (no AI calls)
items = storage.analysed_items()
old_news = sum(1 for i in items if i["checker"] != "municipal" and i["analysis"].get("rubric") == "news")
dups = [i for i in items if i["analysis"].get("rubric") == "duplicate"]
news = [i for i in items if i["checker"] != "municipal" and i["analysis"].get("rubric") != "duplicate"]
permits = [i for i in items if i["checker"] == "municipal"]


def score_of(i):
    a = i["analysis"]
    if a.get("rubric") == "news":  # analysed with the old 0-5 method: shown as 0 until reanalyse.bat is run
        return 0
    return int(a.get("relevance_score", 0))


def region_weight(i):
    return REGION_WEIGHT.get(i["region"]) or 0


def iso_date(d):
    """'August 20, 2026' -> '2026-08-20' so all dates look the same and sort correctly."""
    from datetime import datetime
    try:
        return datetime.strptime(d, "%B %d, %Y").strftime("%Y-%m-%d")
    except (TypeError, ValueError):
        return (d or "")[:10]


def _valid_iso_date(value):
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def rank_key(i):
    # 1) higher score first, 2) newer first, 3) region with a bigger share of RioCan's fair value first
    return (score_of(i), iso_date(i["date"]), region_weight(i))


def badge(score):
    return {3: "🔴", 2: "🟠", 1: "🟡"}.get(score, "⚪")


def workflow_steps(a):
    """How the item was judged: the agentic workflow, step by step (Streamlit allows no expander in an expander)."""
    st_ = a.get("steps") or {}
    ex = st_.get("extracted") or {}
    lines = [f"**Why {score_of({'analysis': a})}/{MAX_SCORE}** — {SCALE.get(int(a.get('relevance_score', 0)), '')}"]
    if a.get("way") and a["way"] != "none":
        lines.append(f"Way it reaches RioCan: *{WAYS.get(a['way'], a['way']).split(':')[0]}*")
    if ex:
        lines.append(f"① **Extracted:** {ex.get('event_type', '').replace('_', ' ')} · "
                     f"companies: {', '.join(ex.get('companies', [])) or '—'} · places: {', '.join(ex.get('places', [])) or '—'}")
    if st_.get("facts"):
        lines.append("② **Facts looked up by code:** " + " ".join(f"• {f}" for f in st_["facts"]))
    if st_.get("gate"):
        g = st_["gate"]
        why_not = NOT_RELEVANT.get(g.get("not_relevant_reason") or "", "").split(":")[0]
        lines.append(f"③ **Gate:** {'✅ relevant' if g.get('relevant') else '❌ not relevant'}"
                     f"{f' ({why_not})' if why_not else ''} — *{g.get('reason', '')}*")
        lines.append("④ **Scored with explanation** (RioCan definition, worked examples, facts, document passages)"
                     if g.get("relevant") else "④ Not scored further (gate said no).")
    checks = st_.get("checks") or []
    lines.append("⑤ **Code checks:** " + ("; ".join(checks) if checks else "✅ numbers and property names match the record and facts"))
    st.markdown("  \n".join(lines))


def permit_breakdown(a):
    c = a.get("criteria", {})
    lines = [f"{'✅' if v.get('met') else '❌'} {k.replace('_', ' ').capitalize()} — *{v.get('reason', '')}*" for k, v in c.items()]
    st.markdown(f"**Why {a.get('relevance_score', 0)}/{MAX_SCORE}:**  \n" + "  \n".join(lines))


# ---------- Tab 1: news updates from all news checkers ----------
if page == "Updates":
    run = storage.last_run()
    overview = st.columns(4)
    overview[0].metric("Priority alerts", sum(score_of(i) >= ALERT for i in news))
    overview[1].metric("New in last check", run["new"] if run else "—")
    overview[2].metric("Revised pages", sum(bool(i["analysis"].get("revision")) for i in news))
    overview[3].metric("Nearby permit alerts", sum(score_of(i) >= ALERT for i in permits))
    st.write("")
    # ----- B. Search + quick filters -----
    c_search, c_more = st.columns([6, 1], vertical_alignment="bottom")
    query = c_search.text_input("Search", placeholder='Search headlines, tenants or places… e.g. "Loblaw", "CSDS 2", "Calgary"',
                                label_visibility="collapsed")
    n_active = sum(bool(st.session_state.get(k)) for k in ("f_ck", "f_rg", "f_min", "f_src", "f_tp"))
    with c_more.popover(f"Filters ({n_active})" if n_active else "Filters", icon=":material/filter_list:",
                        type="secondary"):
        ck = st.multiselect("Checker", sorted({i["checker"] for i in news}), format_func=lambda k: CHECKERS.get(k, k),
                            key="f_ck")
        rg = st.multiselect("Region", sorted({i["region"] for i in news}), key="f_rg")
        src = st.multiselect("Source", sorted({i["outlet"] or "" for i in news} - {""}), key="f_src")
        tp = st.multiselect("Topic", sorted({i["analysis"].get("topic") or "" for i in news} - {""}), key="f_tp")
        sort_by = st.radio("Sort by", ["Relevance", "Newest first"], horizontal=True, key="f_sort")
        min_score = st.slider(f"Min score (0–{MAX_SCORE})", 0, MAX_SCORE, 0, key="f_min")
    QUICK = ["Alerts (2–3)", "Primary sources only", "Tenants", "Revised", "Last 7 days", "Show routine"]
    quick = st.pills("Quick filters", QUICK, selection_mode="multi", label_visibility="collapsed") or []

    from datetime import date, timedelta
    week_ago = (date.today() - timedelta(days=7)).isoformat()

    def keep(i):
        a = i["analysis"]
        text = " ".join([i["title"], a.get("headline", ""), a.get("summary", ""), a.get("tenant", ""), i["region"],
                         i["outlet"] or ""]).lower()
        return ((not query or query.lower() in text)
                and ("Alerts (2–3)" not in quick or score_of(i) >= ALERT)
                and ("Primary sources only" not in quick or i["is_primary"])
                and ("Tenants" not in quick or i["checker"] == "tenants")
                and ("Revised" not in quick or a.get("revision"))
                and ("Last 7 days" not in quick or (iso_date(i["date"]) or "") >= week_ago)
                and ("Show routine" in quick or query or a.get("substantive") or a.get("revision"))
                and (not ck or i["checker"] in ck) and (not rg or i["region"] in rg) and score_of(i) >= min_score
                and (not src or i["outlet"] in src) and (not tp or a.get("topic") in tp))

    by_date = lambda i: (iso_date(i["date"]) or "", score_of(i))  # noqa: E731
    shown = sorted([i for i in news if keep(i)], key=by_date if sort_by == "Newest first" else rank_key, reverse=True)
    st.subheader(f"Review queue · {len(shown)} updates")
    st.caption("Relevance 0–3 · scores 2–3 are alerts. Open an update for its business impact and suggested action.")
    if not news:
        st.info("No updates yet. Click 'Run checks now' in the sidebar.")
    elif not shown:
        st.info("Nothing matches. Remove a filter, or tick 'Show routine' to include routine items.")
    if old_news:
        st.warning(f"{old_news} item(s) were analysed with the old 0–5 method and show as 0. "
                   "Double-click reanalyse.bat to re-analyse them with the current workflow.")
    for i in shown:
        a = i["analysis"]
        sc = score_of(i)
        label = f"{sc}/{MAX_SCORE} · {a.get('headline', i['title'])}"
        with st.expander(label):
            source_type = "Primary source" if i["is_primary"] else "Secondary source"
            st.caption(f"{CHECKERS.get(i['checker'], i['checker'])} · {i['region']} · {iso_date(i['date']) or 'Date unavailable'} · {source_type}")
            left, right = st.columns([3, 2])
            with left:
                if a.get("revision"):
                    r = a["revision"]
                    st.markdown(f"**Revision of an existing official page** — compared with the copy saved on {r['since']}"
                                + (" *(simulated example for the demo)*" if r.get("simulated") else "") + ":")
                    st.markdown("\n".join([f"- ➕ {l}" for l in r["added"]] + [f"- ➖ ~~{l}~~" for l in r["removed"]]))
                if a.get("what_happened"):
                    st.markdown(f"**What happened:** {a.get('what_happened')}  \n"
                                f"**Property or tenant affected:** {a.get('touches', 'none')}  \n"
                                f"**Effect on rent, occupancy, costs or risk:** {a.get('effect', '')}  \n"
                                f"**Direction of impact:** {a.get('direction', 'unclear')}  \n"
                                f"**Suggested next step:** {a.get('next_step')}")
                else:
                    st.markdown(f"**What changed:** {a.get('summary')}  \n"
                                f"**Why it matters to RioCan:** {a.get('why_it_matters')}  \n"
                                f"**Suggested next step:** {a.get('next_step')}")
                if i.get("also"):
                    st.markdown("**Also reported by:** " + ", ".join(
                        f"[{d['outlet']}]({d['url']}) ("
                        + (f"similarity {x}" if isinstance(x := d['analysis'].get('similarity'), float) else str(x)) + ")"
                        for d in i["also"]))
                st.markdown(f"[Open source ↗]({i.get('link', i['url']).split('#revised-')[0]}) · {i['outlet'] or 'source'} · "
                            f"region: {region_label(i['region'])}")
            with right:
                with st.container(border=True):
                    st.markdown("**Review priority**")
                    st.write(SCALE.get(sc, "Review the source for context."))
                    st.caption("Source reliability: " + (i.get("reliability") or "Not rated"))
                    if not a.get("confirmed", i["is_primary"]):
                        st.caption("Not yet confirmed. Check the original source.")
                with st.popover("Analysis details", icon=":material/info:"):
                    workflow_steps(a)
                    if a.get("evidence_pages"):
                        st.caption("Evidence: " + ", ".join(map(str, a["evidence_pages"])))

    with st.expander("About relevance and duplicate handling"):
        st.caption(f"{len(dups)} duplicate reports grouped under the original story. Scores use RioCan’s 0–3 relevance definition.")
        st.markdown("A record is **relevant** if it is about RioCan, one of its properties or tenants, or could change "
                    "RioCan's rent, occupancy, costs or rights.  \n"
                    + "  \n".join(f"**{k}** — {v}" for k, v in SCALE.items()))
        st.markdown("**Six ways news reaches RioCan:** " + " · ".join(v.split(":")[0] for v in WAYS.values())
                    + "  \n**Not relevant when:** " + " · ".join(v.split(":")[0] for v in NOT_RELEVANT.values()))
        st.markdown("**Workflow for every new item:** ① the AI extracts the facts in a fixed format → ② code looks up "
                    "RioCan properties, tenants, competitors and places it touches, and hybrid search finds passages in "
                    "RioCan's documents → ③ a gate asks the AI *is this relevant? yes/no* → ④ only a *yes* is scored "
                    "0–3, with the explanation written before the score → ⑤ code checks the answer (score range, place rule, "
                    "every number and property name must appear in the record or the facts). Duplicates are removed first.")
        st.caption("Equal scores: newest first, then the region with the bigger share of RioCan's fair value.")


# ---------- Tab 2: municipal permits near RioCan properties ----------
if page == "Municipal activity":
    st.subheader("Nearby building activity")
    st.markdown("Building permits from city open data (official, primary sources) **within about 1 km of a RioCan property**. "
                "Toronto data has no coordinates, so distance there (marked *est.*) is estimated from street numbers on the same street "
                "(metres per number measured on RioCan's own properties, e.g. about 3.4 m on Bloor St W).")
    c1, c2 = st.columns(2)
    prg = c1.multiselect("Region ", sorted({i["region"] for i in permits}))
    pmin = c2.slider(f"Min score (0–{MAX_SCORE}) ", 0, MAX_SCORE, 1)
    pshown = sorted([i for i in permits if (not prg or i["region"] in prg) and score_of(i) >= pmin],
                    key=rank_key, reverse=True)
    by_prop = Counter(i["analysis"].get("property") for i in pshown)
    if pshown:
        st.caption(f"{len(pshown)} permit(s) shown. Most activity near: "
                   + ", ".join(f"{k} ({v})" for k, v in by_prop.most_common(5)))
    else:
        st.info("No permits yet — run checks in Live mode (no API key needed for permits).")
    with st.expander("How the permit score is calculated (by code, RioCan's 0–3 scale)"):
        st.markdown("\n".join(f"- {r}" for r in PERMIT_RULES))
    st.caption("Click a row to see the details.")
    for i in pshown[:100]:
        a = i["analysis"]
        sc = score_of(i)
        est = " est." if "street numbers" in a.get("why_it_matters", "") else ""
        dist = f"~{a['distance_m']} m{est}" if a.get("distance_m") is not None else ""
        upd = (f" · 📝 status {a['revision']['removed'][0].split(': ', 1)[-1]} → "
               f"{a['revision']['added'][0].split(': ', 1)[-1]}") if a.get("revision") else ""
        label = (f"{badge(sc)} {sc}/{MAX_SCORE} · {i['region']} · {iso_date(i['date']) or 'n/a'} — "
                 f"{a['headline']} ({dist}){upd}")
        with st.expander(label):
            st.markdown(f"**What:** {a['summary']}  \n"
                        f"**Why it matters to RioCan:** {a['why_it_matters']}  \n"
                        f"**Source:** {i['outlet']} (Primary, High reliability) · **Permit:** {i['url']} · "
                        f"**Region:** {region_label(i['region'])}")
            permit_breakdown(a)
    if len(pshown) > 100:
        st.caption(f"Showing the top 100 of {len(pshown)}. Raise the minimum score to narrow the list.")

# ---------- Tab 3: ESG gap checker ----------
if page == "ESG review":
    esg_view = st.segmented_control("ESG workspace", ["Guidance comparison", "Climate baseline", "Disclosure search"],
                                    default="Guidance comparison", key="esg_view", selection_mode="single")
    st.caption("Public-data screening suggestions. Validate interpretation and applicability before acting.")
    if esg_view == "Guidance comparison":
        guidance_items = monitored_guidance()
        prepared_choices = {
            "Prepared GRESB 2026 scope update": ("gresb", "gresb-ghg-scope-2026-prepared"),
            "Prepared CSSB proposal example": ("cssb", "cssb-ghg-proposal-2026-05-20"),
        }
        custom_choice = "Enter an official guidance URL"
        choices = list(prepared_choices) + [
            f"{item['date']} · {item['title']}" for item in guidance_items
        ] + [custom_choice]
        picker_col, compare_col = st.columns([4, 1.3], vertical_alignment="bottom")
        selected_guidance = picker_col.selectbox("Guidance update", choices)
        compare_clicked = (compare_col.button("Compare guidance", type="primary", width="stretch")
                           if selected_guidance != custom_choice else False)
        prepared = prepared_choices.get(selected_guidance)
        chosen_item = (guidance_items[choices.index(selected_guidance) - len(prepared_choices)]
                       if prepared is None and selected_guidance != custom_choice else None)
        custom_url = ""
        if selected_guidance == custom_choice:
            st.caption("Use a public CSSB, IFRS/ISSB, OSC or GRESB page or PDF. One fresh comparison may use "
                       "two OpenRouter chat calls and one embedding call; unchanged sources are cached.")
            with st.form("custom_guidance_form"):
                custom_url = st.text_input("Official guidance URL", placeholder="https://...", max_chars=2000).strip()
                custom_title = st.text_input("Guidance title", max_chars=300).strip()
                custom_date = st.text_input("Publication date (YYYY-MM-DD, if known)", max_chars=10).strip()
                custom_focus = st.text_input("PDF section to focus on (optional)", max_chars=200).strip()
                submitted = st.form_submit_button("Compare official guidance", type="primary")
            if submitted:
                if offline:
                    st.error("Select Live mode to fetch an official source. Prepared examples work offline.")
                elif not custom_url or len(custom_title) < 5:
                    st.error("Enter the official URL and a descriptive title before comparing.")
                elif custom_date and (len(custom_date) != 10 or
                                      not _valid_iso_date(custom_date)):
                    st.error("Use YYYY-MM-DD for the publication date, or leave it blank.")
                else:
                    try:
                        st.session_state["guidance_comparison"] = compare_monitored_update({
                            "url": custom_url, "title": custom_title, "date": custom_date or "unknown",
                            "outlet": "Official guidance", "focus": custom_focus,
                        })
                    except Exception as e:
                        st.error(f"Comparison could not complete: {e}")
        elif compare_clicked:
            try:
                if chosen_item and offline:
                    raise RuntimeError("Select Live mode to fetch a monitored source; prepared examples work offline.")
                st.session_state["guidance_comparison"] = (
                    compare_monitored_update(chosen_item) if chosen_item else demo_comparison(prepared[0])
                )
            except Exception as e:
                st.error(f"Comparison could not complete: {e}")
        comparison_result = st.session_state.get("guidance_comparison")
        if comparison_result and ((prepared and comparison_result["id"] == prepared[1]) or
                                  (chosen_item and comparison_result["mode"] == "Live" and
                                   comparison_result["guidance"]["url"] == chosen_item["url"].split("#revised-")[0]) or
                                  (selected_guidance == custom_choice and comparison_result["mode"] == "Live" and
                                   comparison_result["guidance"]["url"] == custom_url.split("#revised-")[0])):
            guidance = comparison_result["guidance"]
            comparison = comparison_result["comparison"]
            st.caption(f"{comparison_result['mode']} · {guidance['stage']} · Published {guidance['published']}")
            finding_banner(comparison["finding"])
            evidence_col, action_col = st.columns([1.65, 1], gap="large")
            with evidence_col:
                with st.container(border=True, key="rc_guidance"):
                    st.subheader("Guidance update")
                    st.write(guidance["change"])
                    st.markdown(f"[Open official guidance]({guidance['url']}) · {guidance['publisher']}")
                    if guidance.get("source_location"):
                        st.caption(guidance["source_location"])
                with st.container(border=True, key="rc_evidence"):
                    st.subheader("RioCan disclosure evidence")
                    st.write(comparison["explanation"])
                    for ref in comparison.get("evidence_refs", []):
                        st.markdown(f"- [{ref['label']}]({ref['url']})")
                with st.expander("Source verification & analysis details"):
                    if comparison_result.get("model"):
                        st.caption(f"Checked {comparison_result.get('checked', 'earlier')} · Model {comparison_result['model']} · Prompt {comparison_result.get('prompt_version', 'earlier')}")
                    source_audit = audit_references(comparison.get("evidence_refs", []))
                    st.caption(f"{source_audit['resolved']}/{source_audit['checked']} cited locations resolve. This verifies locations, not interpretation or applicability.")
                    for problem in source_audit["problems"]:
                        st.warning(f"{problem['label']}: {problem['reason']}")
                    if guidance.get("source_excerpt"):
                        st.markdown("**Captured official text**")
                        st.caption(f"Retrieved {guidance.get('retrieved_at', 'earlier')} · SHA-256 {guidance.get('source_sha256', '')[:12]}")
                        st.write(guidance["source_excerpt"])
                    for source in comparison_result.get("disclosure_sources", []):
                        st.markdown(f"- [{source['name']}]({source['url']}) · SHA-256 `{source['sha256'][:12]}`")
            with action_col:
                with st.container(border=True, key="rc_followup"):
                    st.subheader("Suggested follow-up")
                    st.write(comparison["review_action"])
                    st.markdown("**Applicability to RioCan**")
                    st.write(comparison["applicability"])
                with st.container(border=True, key="rc_review"):
                    st.subheader("Review record")
                    st.caption("Local notes for a future reviewer. Unreviewed results are not approved findings.")
                    review = get_review(comparison_result["id"])
                    review_status = st.selectbox("Reviewer status", REVIEW_STATUSES,
                                                index=REVIEW_STATUSES.index(review["status"]),
                                                key=f"review_status_{comparison_result['id']}")
                    review_note = st.text_area("Reviewer note", value=review.get("note", ""),
                                              key=f"review_note_{comparison_result['id']}")
                    if st.button("Save review", key=f"save_review_{comparison_result['id']}", width="stretch"):
                        save_review(comparison_result["id"], review_status, review_note)
                        st.success("Review saved.")
        else:
            with st.container(border=True, key="rc_empty"):
                st.subheader("Start a guidance review")
                st.write("Choose a guidance update above, then compare it with RioCan’s public disclosures.")
                st.caption("Prepared examples work offline. Fresh comparisons require Live mode and an OpenRouter key.")
    elif esg_view == "Climate baseline":
        st.subheader("Baseline climate disclosure screen")
        if offline:
            baseline_view = st.selectbox("Baseline view", [
                "Saved live screen · November 29, 2026 (three documents)",
                "Earlier prepared example (two documents)",
            ])
            if baseline_view.startswith("Saved live"):
                gap = saved_live_snapshot()
                gap_label = "Dated replay of a real Live AI screen. This display makes no API call."
            else:
                gap = sample_gap_check()
                gap_label = "Prepared example, not a live AI run. This display makes no API call."
            st.markdown("The selected result screens the main **CSDS 2** climate disclosure topics against the "
                        "RioCan documents named below. These are screening suggestions, not verified coverage "
                        "or regulatory compliance findings.")
        else:
            st.markdown("Screens the main **CSDS 2** climate disclosure topics against RioCan's **2026 ESG Report**, "
                        "**2026 ESG Supplement**, and Annual Report passages linked by the Supplement. "
                        "These are AI screening suggestions, not verified coverage or regulatory compliance findings.")
            if st.button("Run gap check", type="primary"):
                with st.status("Checking requirements...", expanded=True) as status:
                    try:
                        st.session_state["gap"] = run_gap_check(offline=False, log=st.write)
                        st.session_state["gap_mode"] = "Live"
                        status.update(label="Gap check complete", state="complete")
                    except Exception as e:
                        status.update(label="Error", state="error")
                        st.error(f"{e}\n\nLive mode needs the ESG Report, ESG Supplement, Annual Report, and an OpenRouter key. "
                                 "Sample mode shows a dated replay or prepared example.")
            if st.session_state.get("gap_mode") == "Live" and st.session_state.get("gap"):
                gap = st.session_state["gap"]
                gap_label = "Result of the live check you just ran."
            else:
                gap, gap_label = last_gap_check()
        if gap:
            st.caption(gap_label)
            counts = Counter(r["status"] for r in gap["results"])
            m1, m2, m3 = st.columns(3)
            m1.metric("Topic evidence found", counts.get("Covered", 0))
            m2.metric("Partial topic evidence", counts.get("Partial", 0))
            m3.metric("Possible gap", counts.get("Gap", 0))
            st.caption(f"Document: {gap['document']}. {gap['note']}")
            if gap.get("sources"):
                with st.expander("Public document versions used for this screen"):
                    for source in gap["sources"]:
                        st.markdown(f"- [{source['name']}]({source['url']}) · SHA-256 `{source['sha256'][:12]}`")
            source_audit = audit_references(baseline_references(gap))
            st.caption(f"Automated source-location check: {source_audit['resolved']}/{source_audit['checked']} cited locations resolve in the bundled RioCan documents. This checks locations, not the meaning of the passages.")
            if source_audit["problems"]:
                st.warning("Some cited locations need repair: " + "; ".join(
                    f"{item['label']} ({item['reason']})" for item in source_audit["problems"]))
            order = {"Review needed": 0, "Gap": 1, "Partial": 2, "Covered": 3}
            for r in sorted(gap["results"], key=lambda r: order.get(r["status"], 3)):
                status_label = {"Covered": "Topic evidence found", "Partial": "Partial topic evidence",
                                "Gap": "Possible gap", "Review needed": "Review needed"}.get(r["status"], r["status"])
                with st.expander(f"{status_label} · {r['area']}: {r['requirement']}"):
                    st.markdown(f"**Disclosure evidence:** {r.get('evidence', 'n/a')}")
                    st.markdown(f"**Review action:** {r.get('action', 'n/a')}")
                    if r.get("evidence_refs"):
                        st.markdown("**Source locations:**")
                        for ref in r["evidence_refs"]:
                            st.markdown(f"- [{ref['label']}]({ref['url']})")
                    elif r.get("pages"):
                        report_url = next(d["url"] for d in RIOCAN_DOCS if d["id"] == "esg")
                        links = ", ".join(f"[p. {page}]({report_url}#page={page})" for page in r["pages"])
                        st.markdown(f"**ESG Report pages consulted:** {links}")
            st.caption("AI-only screening. A RioCan specialist would need to validate interpretation and applicability before operational use.")
        else:
            st.info("Click 'Run gap check'.")
    elif esg_view == "Disclosure search":
        st.subheader("Search RioCan's public disclosures")
        st.caption("Paste a sentence from new guidance or enter a topic. This keyword search uses no AI or OpenRouter credits. "
                   "It finds passages to inspect; it does not judge applicability or identify a reporting gap.")
        public_query = st.text_area("Guidance sentence or topic", max_chars=1000,
                                    placeholder="For example: landlord-controlled tenant spaces GHG operational control")
        if st.button("Find public passages"):
            try:
                st.session_state["public_evidence_search"] = {
                    "query": " ".join(public_query.split()),
                    "results": search_public_evidence(public_query),
                }
            except ValueError as error:
                st.warning(str(error))
        public_search = st.session_state.get("public_evidence_search")
        if public_search and public_search["query"] == " ".join(public_query.split()):
            if not public_search["results"]:
                st.info("No matching passages found in the three bundled RioCan documents.")
            for hit in public_search["results"]:
                with st.expander(hit["label"]):
                    st.markdown(f"[Open source location]({hit['url']})")
                    st.write(hit["excerpt"])

# ---------- Tab 4: reference data (official RioCan data the checkers use) ----------
if page == "Portfolio":
    portfolio_view = st.segmented_control("Portfolio view", ["Properties & regions", "Tenants", "Source documents"], default="Properties & regions", key="portfolio_view")
    props = properties()
    t = load_tenants()
    st.write("")
    if portfolio_view == "Properties & regions":
        st.subheader("RioCan regions")
        props = properties()
        st.dataframe([{"Region": r, "% of fair value (Q3 2026)": w,
                       "Properties": sum(1 for p in props if p["region"] == r)}
                      for r, w in REGION_WEIGHT.items() if w is not None], hide_index=True)
        st.caption("Source: RioCan Supplemental Information Q3 2026, p. 2. Property counts: RioCan leasing website (159 properties).")
        st.map([{"lat": p["lat"], "lon": p["lng"]} for p in props if p.get("lat")],
               latitude=47.5, longitude=-96.0, zoom=3, size=12000, color="#D6001C")
        st.caption("Each dot is a RioCan property. Zoom in on Toronto to see the GTA cluster.")
        from regions import aif_properties
        aif = aif_properties()
        with st.expander(f"All {len(aif) or len(props)} RioCan properties with major tenants"):
            if aif:
                st.dataframe([{"Property": p["name"], "City": p["city"], "Prov.": p["province"], "Ownership %": p["ownership_pct"],
                               "NLA at RioCan's interest (sq ft)": p["nla_riocan_sqft"], "Major tenants": ", ".join(p["major_tenants"]),
                               "% leased": p["pct_leased"], "Has coordinates": "yes" if p["lat"] else "—"} for p in aif],
                             hide_index=True)
                st.caption("Source: RioCan 2026 Annual Information Form, property schedule (as at Dec 31, 2025). "
                           "Coordinates from RioCan's leasing website where names match.")
            else:
                st.dataframe([{k: p[k] for k in ("name", "address", "city", "region", "type", "gla_sqft")} for p in props],
                             hide_index=True)

    elif portfolio_view == "Tenants":
        st.subheader(f"Top {len(t['tenants'])} tenants ({sum(x['rent_pct'] for x in t['tenants']):.1f}% of rent)")
        st.dataframe([{"Rank": x["rank"], "Tenant": x["name"], "% of rent": x["rent_pct"],
                       "Locations": x.get("locations"), "NLA (000 sq ft)": x.get("nla_k_sqft"),
                       "Lease term left (yrs)": x.get("lease_term_yrs"),
                       "Brands (RioCan footnotes)": ", ".join(x["brands"]),
                       "Team-added aliases": ", ".join(x["team_aliases"]) or "—"} for x in t["tenants"]], hide_index=True)
        st.caption(f"Source: {t['source']}. {t['note']}")
    elif portfolio_view == "Source documents":
        from riocan_docs import available_docs
        st.subheader("RioCan documents used for RAG")
        docs = available_docs()
        st.markdown("\n".join(f"- {d['name']}" for d in docs) or "No documents yet — double-click build_index.bat.")
        st.caption("Each page is split into ~1,000-character passages and embedded (openai/text-embedding-3-small); "
                   "the AI cites them as document + page.")

# ---------- Tab 5: daily digest ----------
if page == "Digest":
    st.subheader("Daily briefing")
    st.markdown(f"An email-style summary of new items scoring **{MIN_SCORE}/{MAX_SCORE} or higher** in the last 24 hours, grouped by "
                "checker, plus revised official pages and the top permits. On a quiet day it lists the top items of the week. "
                "The daily schedule (schedule_daily.bat) can create it automatically every morning.")
    if st.button("Create today's digest"):
        path, html, n = build_digest()
        st.session_state["digest"] = (path, html)
        st.success(f"Saved {path} ({n} items).")
    if "digest" in st.session_state:
        path, html = st.session_state["digest"]
        st.download_button("Download digest (HTML)", html, file_name=path.replace("\\", "/").split("/")[-1],
                           mime="text/html")
        if st.button("Email to approved recipients"):
            try:
                st.info(send_digest(html))
            except Exception as e:
                st.error(f"Email failed: {e}")
        import streamlit.components.v1 as components
        components.html(html, height=900, scrolling=True)


# ---------- Tab 6: testing on labelled real records ----------
if page == "Validation":
    st.subheader("Evaluation results")
    st.caption("The 147-record evaluation below measures news relevance, not ESG finding accuracy. Scores were used during development; they are not independent operational validation.")
    import json as _json
    import os as _os
    path = _os.path.join("testing", "summary.json")
    if not _os.path.exists(path):
        st.info("No test results yet. Double-click evaluate.bat to run the methods on the labelled test set.")
    else:
        with open(path, encoding="utf-8") as f:
            summ = _json.load(f)
        ts = summ["test_set"]
        st.markdown(f"**{ts['records']} labelled real records** — "
                    + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in ts["by_kind"].items())
                    + f". Labels (0–3, RioCan's definition): " + ", ".join(f"{k}: {v}" for k, v in sorted(ts["labels"].items()))
                    + ". An **alert** is a score of 2 or 3.")
        rows = list(summ["methods"].items()) + ([("System", summ["system"])] if summ.get("system") else [])
        st.dataframe([{"Method": f"{m} — {s_['description']}", "Exact": f"{s_['exact_accuracy']:.0%}",
                       "Within 1": f"{s_['within_1']:.0%}", "Mean abs. error": s_["mae"],
                       "Relevant vs not": f"{s_['relevant_vs_not_accuracy']:.0%}",
                       "Alert precision": f"{s_['alert_precision']:.0%}", "Alert recall": f"{s_['alert_recall']:.0%}",
                       "Alert F1": s_["alert_f1"]} for m, s_ in rows], hide_index=True)
        st.caption("A = just ask the LLM; B = one call with RioCan's definition, facts and passages; C = our agentic workflow "
                   "(v1 = first version; v2 = after error analysis: code-first gate, AIF property names, RioCan's own examples). "
                   "C variants change the retrieval (keyword vs hybrid search, k = passages given). "
                   "System = C for news and planning records, code rules for building permits (as on the dashboard).")
        best = "C2" if "C2" in summ["methods"] else "C"
        st.markdown(f"**By record type (workflow {best})**")
        st.dataframe([{"Type": k.replace("_", " "), "Records": v.get(best, {}).get("n"),
                       "Exact": f"{v.get(best, {}).get('exact_accuracy', 0):.0%}", "Within 1": f"{v.get(best, {}).get('within_1', 0):.0%}",
                       "Alert recall": f"{v.get(best, {}).get('alert_recall', 0):.0%}"} for k, v in summ["by_kind"].items()],
                     hide_index=True)
        dis = summ.get("disagreements_C", [])
        with st.expander(f"Where the dashboard's workflow disagrees with the label ({len(dis)} records)"):
            st.dataframe([{"ID": d["id"], "Type": d["kind"].replace("_", " "), "Record": d["title"], "Label": d["label"],
                           "C": d["predicted"], "Label reason": d["label_explanation"]} for d in dis], hide_index=True)
