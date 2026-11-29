"""Testing (Minimum Expectations #8): run several relevance methods on the labelled test set and report performance.

Test set: testing/test_set.jsonl - 147 real records (86 news items, 20 Toronto development applications, 12 building
permits, 14 council agenda items and 15 by-laws from Ottawa, Calgary and Mississauga eSCRIBE agendas), each labelled
0-3 with an explanation using RioCan's definition. v1 methods (C*) were run on the first 118 records only.

Methods compared (same model, same records):
  A  Ask the LLM        - one call: "how relevant is this to RioCan, 0-3?" (no definition, facts or evidence)
  B  One informed call  - RioCan's definition, six ways, worked examples, facts looked up by code and RAG passages,
                          but a single call (no extraction step, no gate)
  C  Agentic workflow   - our pipeline: extract -> facts + RAG -> gate -> score with explanation -> code checks
  C_keyword_k4 / C_hybrid_k8 - the workflow with other retrieval settings (search method and k)
System = what the dashboard uses: C for news and planning records, the code rules for building permits.

Run:  python evaluate.py   (or double-click evaluate.bat). Results are cached per record, so a re-run resumes.
Outputs: testing/results/<method>.jsonl, testing/summary.json, testing/report.md
"""
import json
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv

load_dotenv()
from analyzer import _ask_ai  # noqa: E402
from config import AI_WORKERS  # noqa: E402
from relevance import ALERT, DEFINITION, NOT_RELEVANT, SCALE, WAYS  # noqa: E402
from riocan_docs import cite, find_relevant  # noqa: E402
from workflow import assess, baseline, lookup_facts  # noqa: E402

DIR = "testing"
METHODS = {
    "A": "Ask the LLM (one call, no definition)",
    "B": "One informed call (definition + facts + RAG, no gate)",
    "C": "Agentic workflow v1 (Nov 25) - hybrid search, k=4",
    "C_keyword_k4": "Agentic workflow v1 - keyword search only, k=4",
    "C_hybrid_k8": "Agentic workflow v1 - hybrid search, k=8",
    "C2": "Agentic workflow v2 (code-first gate, AIF property names, RioCan's examples) - hybrid search, k=4",
    "C2_keyword_k4": "Agentic workflow v2 - keyword search only, k=4",
}
SYSTEM_METHOD = "C2"  # the workflow the dashboard uses now
FROZEN = {"C", "C_keyword_k4", "C_hybrid_k8"}  # v1 code no longer exists: report its saved results, never run it again

ONE_CALL_PROMPT = DEFINITION + """

News reaches RioCan in six ways:
""" + "\n".join(f"- {k}: {v}" for k, v in WAYS.items()) + """
Not relevant when:
""" + "\n".join(f"- {k}: {v}" for k, v in NOT_RELEVANT.items()) + """
Score from 0 to 3:
""" + "\n".join(f"- {k}: {v}" for k, v in SCALE.items()) + """

RECORD (source: {source})
TITLE: {title}
TEXT: {text}

FACTS LOOKED UP BY CODE:
{facts}

PASSAGES FROM RIOCAN'S DOCUMENTS:
{passages}

Return ONLY a JSON object: {{"explanation": "what happened, what it touches, effect on RioCan", "score": 0, 1, 2 or 3}}"""


def load_set():
    with open(os.path.join(DIR, "test_set.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def agenda_filter(r):
    """For council agenda items and by-laws: the code filter the dashboard runs first. Returns (kept, facts)."""
    from pipeline import _escribe_filter
    from sources import load_sources
    src = next((s for s in load_sources() if s["kind"] == "escribe" and s["city"] in r["source"]), None)
    if not src:
        return True, []
    kept = _escribe_filter(src, [{"title": r["title"], "snippet": ""}])[0]
    return bool(kept), (kept[0].get("facts", []) if kept else [])


def run_one(method, r):
    rec = {"title": r["title"], "text": r["text"], "source": r["source"], "outlet": r["source"], "date": r["date"]}
    if method == "A":
        out = baseline(rec, _ask_ai)
        return {"score": out["score"], "explanation": out.get("explanation", "")}
    if method == "B":
        passages = find_relevant(f"{r['title']} {r['text'][:500]}", top_k=4)
        out = _ask_ai(ONE_CALL_PROMPT.format(
            source=r["source"], title=r["title"], text=r["text"][:3000] or "(headline only)",
            facts="\n".join(f"- {f}" for f in lookup_facts(f"{r['title']} {r['text']}")),
            passages="\n\n".join(f"[{cite(p)}] {p['text']}" for p in passages) or "(none)"))
        try:
            sc = max(0, min(3, int(out.get("score", 0))))
        except (TypeError, ValueError):
            sc = 0
        return {"score": sc, "explanation": out.get("explanation", "")}
    search, k = {"C": ("hybrid", 4), "C_keyword_k4": ("keyword", 4), "C_hybrid_k8": ("hybrid", 8),
                 "C2": ("hybrid", 4), "C2_keyword_k4": ("keyword", 4)}[method]
    extra = agenda_filter(r)[1] if r["kind"] in ("council_agenda", "by_law") else []
    a = assess(rec, _ask_ai, find_passages=lambda q: find_relevant(q, top_k=k, method=search),
               checker=r["checker"], apply_place_rule=r["checker"] == "tenants", extra_facts=extra)
    return {"score": a["relevance_score"], "explanation": a.get("why_it_matters", ""),
            "gate": (a.get("steps") or {}).get("gate", {}).get("relevant"), "checks": (a.get("steps") or {}).get("checks", [])}


def run_method(method, records, log=print):
    path = os.path.join(DIR, "results", f"{method}.jsonl")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    done = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                done[d["id"]] = d
    todo = [] if method in FROZEN else [r for r in records if r["id"] not in done]
    log(f"{method}: {len(done)} cached, {len(todo)} to run ...")

    def job(r):
        try:
            return {"id": r["id"], **run_one(method, r)}
        except Exception as e:
            return {"id": r["id"], "error": f"{type(e).__name__}: {str(e)[:120]}"}

    with ThreadPoolExecutor(max_workers=AI_WORKERS) as pool, open(path, "a", encoding="utf-8") as f:
        for res in pool.map(job, todo):
            if "error" in res:
                log(f"  {res['id']} failed: {res['error']}")
                continue
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
            f.flush()
            done[res["id"]] = res
    return done


def metrics(pairs):
    """pairs = [(label, predicted)] on the 0-3 scale."""
    n = len(pairs)
    if not n:
        return {}
    tp = sum(1 for y, p in pairs if y >= ALERT and p >= ALERT)
    fp = sum(1 for y, p in pairs if y < ALERT and p >= ALERT)
    fn = sum(1 for y, p in pairs if y >= ALERT and p < ALERT)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    rel_ok = sum(1 for y, p in pairs if (y >= 1) == (p >= 1))
    return {"n": n,
            "exact_accuracy": round(sum(1 for y, p in pairs if y == p) / n, 3),
            "within_1": round(sum(1 for y, p in pairs if abs(y - p) <= 1) / n, 3),
            "mae": round(sum(abs(y - p) for y, p in pairs) / n, 3),
            "relevant_vs_not_accuracy": round(rel_ok / n, 3),
            "alert_precision": round(prec, 3), "alert_recall": round(rec, 3),
            "alert_f1": round(2 * prec * rec / (prec + rec), 3) if prec + rec else 0.0,
            "confusion": {f"{y}->{p}": c for (y, p), c in sorted(Counter(pairs).items())}}


def innovation(records, results):
    """Test results for the extra features (Minimum Expectations: 'show what each adds with a result from your tests')."""
    out = {}
    permits = [r for r in records if r["kind"] == "building_permit"]
    if permits and SYSTEM_METHOD in results:  # permits scored by code rules vs by the LLM workflow
        out["permits_code_vs_llm"] = {
            "code_rules": metrics([(r["label_score"], r["system_code_score"]) for r in permits]),
            "llm_workflow": metrics([(r["label_score"], results[SYSTEM_METHOD][r["id"]]["score"])
                                     for r in permits if r["id"] in results[SYSTEM_METHOD]])}
    agenda = [r for r in records if r["kind"] in ("council_agenda", "by_law")]
    if agenda:  # the code filter in front of the model: how many calls it saves, and does it drop labelled relevant items?
        from pipeline import _escribe_filter
        from sources import load_sources
        srcs = {s["city"]: s for s in load_sources() if s["kind"] == "escribe"}
        kept_ids = set()
        for city, src in srcs.items():
            items = [{"title": r["title"], "snippet": "", "id": r["id"]} for r in agenda if city in r["source"]]
            kept_ids |= {i["id"] for i in _escribe_filter(src, items)[0]}
        rel = [r for r in agenda if r["label_score"] >= 1]
        out["agenda_code_filter"] = {
            "records": len(agenda), "sent_to_model": len(kept_ids),
            "model_calls_saved_pct": round(1 - len(kept_ids) / len(agenda), 3),
            "relevant_labelled": len(rel), "relevant_kept": sum(1 for r in rel if r["id"] in kept_ids),
            "alerts_dropped": [r["id"] for r in agenda if r["label_score"] >= ALERT and r["id"] not in kept_ids],
            "relevant_dropped": [f"{r['id']}: {r['title'][:80]}" for r in rel if r["id"] not in kept_ids]}
    return out


def main(methods=None):
    records = load_set()
    by_id = {r["id"]: r for r in records}
    log_lines = []

    def log(msg):
        print(msg)
        log_lines.append(msg)

    results = {m: run_method(m, records, log) for m in (methods or METHODS)}
    summary = {"test_set": {"records": len(records), "by_kind": Counter(r["kind"] for r in records),
                            "labels": Counter(r["label_score"] for r in records)},
               "methods": {}, "by_kind": {}, "system": {}}
    for m, res in results.items():
        pairs = [(by_id[i]["label_score"], d["score"]) for i, d in res.items()]
        summary["methods"][m] = {"description": METHODS[m], **metrics(pairs)}
        for kind in sorted({r["kind"] for r in records}):
            summary["by_kind"].setdefault(kind, {})[m] = metrics(
                [(by_id[i]["label_score"], d["score"]) for i, d in res.items() if by_id[i]["kind"] == kind])
    if SYSTEM_METHOD in results:  # what the dashboard does: workflow for news/planning, code rules for permits
        R = results[SYSTEM_METHOD]
        def system_score(r):  # permits: code rules; agenda items the code filter drops: 0; the rest: the workflow
            if r["kind"] == "building_permit":
                return r["system_code_score"]
            if r["kind"] in ("council_agenda", "by_law") and not agenda_filter(r)[0]:
                return 0
            return R[r["id"]]["score"]
        sys_pairs = [(r["label_score"], system_score(r)) for r in records if r["id"] in R or r["kind"] == "building_permit"]
        summary["system"] = {"description": f"Dashboard as built: workflow {SYSTEM_METHOD} for news and planning records, "
                                            "code rules for permits, code filter before agenda items", **metrics(sys_pairs)}
        summary["disagreements_C"] = [
            {"id": i, "kind": by_id[i]["kind"], "title": by_id[i]["title"][:120], "label": by_id[i]["label_score"],
             "predicted": d["score"], "label_explanation": by_id[i]["label_explanation"], "model_explanation": d.get("explanation", "")[:300]}
            for i, d in sorted(R.items()) if by_id[i]["kind"] != "building_permit" and abs(d["score"] - by_id[i]["label_score"]) >= 1]
        summary["disagreements_C"] += [
            {"id": r["id"], "kind": r["kind"], "title": r["title"][:120], "label": r["label_score"],
             "predicted": r["system_code_score"], "label_explanation": r["label_explanation"],
             "model_explanation": "Scored by the permit code rules (municipal.py)."}
            for r in records if r["kind"] == "building_permit" and r["system_code_score"] != r["label_score"]]
    summary["innovation"] = innovation(records, results)
    with open(os.path.join(DIR, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1, ensure_ascii=False)

    rows = ["| Method | Records | Exact | Within 1 | MAE | Relevant vs not | Alert precision | Alert recall | Alert F1 |",
            "|---|---|---|---|---|---|---|---|---|"]
    for m, s in list(summary["methods"].items()) + ([("System", summary["system"])] if summary["system"] else []):
        rows.append(f"| {m}: {s['description']} | {s['n']} | {s['exact_accuracy']:.0%} | {s['within_1']:.0%} | {s['mae']:.2f} | "
                    f"{s['relevant_vs_not_accuracy']:.0%} | {s['alert_precision']:.0%} | {s['alert_recall']:.0%} | {s['alert_f1']:.2f} |")
    inn = summary["innovation"]
    extra = ""
    if "permits_code_vs_llm" in inn:
        c, l = inn["permits_code_vs_llm"]["code_rules"], inn["permits_code_vs_llm"]["llm_workflow"]
        extra += (f"\n**Permits: code rules vs LLM workflow** ({c['n']} permits): exact {c['exact_accuracy']:.0%} vs "
                  f"{l.get('exact_accuracy', 0):.0%}, mean error {c['mae']:.2f} vs {l.get('mae', 0):.2f}.\n")
    if "agenda_code_filter" in inn:
        a = inn["agenda_code_filter"]
        extra += (f"\n**Code filter before the model (council agendas and by-laws)**: {a['sent_to_model']} of "
                  f"{a['records']} records sent to the model ({a['model_calls_saved_pct']:.0%} of calls saved); "
                  f"{a['relevant_kept']} of {a['relevant_labelled']} labelled-relevant records kept; "
                  f"alerts dropped: {len(a['alerts_dropped'])}.\n")
    report = (f"# Relevance test results\n\n{len(records)} labelled real records "
              f"({', '.join(f'{v} {k}' for k, v in summary['test_set']['by_kind'].items())}); "
              f"labels: {dict(summary['test_set']['labels'])}. Alert = score 2 or 3.\n\n" + "\n".join(rows) + "\n" + extra)
    with open(os.path.join(DIR, "report.md"), "w", encoding="utf-8") as f:
        f.write(report)
    log(report)
    with open(os.path.join(DIR, "evaluate_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(log_lines))


if __name__ == "__main__":
    main()
