"""One-time independent, low-cost second reading of the presentation cases.

Uses only the public excerpts below. Never sends the first model's decisions to
the second model. Results are saved after each batch so a retry does not spend
credits on completed work.
"""
import json
from pathlib import Path

from openpyxl import load_workbook
from pypdf import PdfReader

from analyzer import post_openrouter
from config import HAS_API_KEY, OPENROUTER_URL


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "testing" / "second_opinion_gpt41mini.json"
MODEL = "openai/gpt-4.1-mini"


def main():
    if not HAS_API_KEY:
        raise RuntimeError("OpenRouter key unavailable")
    pdf = PdfReader(ROOT / "data" / "riocan_esg_report.pdf")
    pages = {n: pdf.pages[n - 1].extract_text() for n in (9, 10)}
    book = load_workbook(ROOT / "data" / "docs" / "RioCan-2026-ESG-Supplement.xlsx", read_only=True, data_only=True)

    def paragraph(page, start, end=None):
        source = pages[page]
        a = source.index(start)
        b = source.index(end, a) if end else len(source)
        return " ".join(source[a:b].split())

    def cells(sheet, refs, limit=1000):
        ws = book[sheet]
        return "; ".join(f"{ref}={str(ws[ref].value)[:limit]}" for ref in refs if ws[ref].value is not None)

    def source(sid, location, excerpt):
        return {"id": sid, "location": location, "excerpt": excerpt}

    risk = paragraph(9, "Managing Climate Risk", "RioCan Kanata")
    initiatives = paragraph(10, "Lowering Energy Consumption", "Looking Ahead")
    cases = [
        {"id": 1, "topic": "Board and management oversight of climate-related risks and opportunities", "sources": [
            source("P9", "ESG Report PDF p. 9", paragraph(9, "Enhance governance and disclosure", "Managing Climate Risk") + " " + risk[risk.index("The framework also specifies"):risk.index("Under the framework")]),
            source("T9-10", "Supplement, TCFD Content Index!B9:C10", cells("TCFD Content Index", ["B9", "C9", "B10", "C10"]))]},
        {"id": 2, "topic": "Climate risks/opportunities and effects on business and strategy", "sources": [
            source("P9", "ESG Report PDF p. 9", risk[:risk.index("Under the framework")]),
            source("T11-12", "Supplement, TCFD Content Index!B11:C12", cells("TCFD Content Index", ["B11", "C11", "B12", "C12"]))]},
        {"id": 3, "topic": "Climate resilience and scenario analysis", "sources": [
            source("P9", "ESG Report PDF p. 9", risk[risk.index("Under the framework"):]),
            source("T13", "Supplement, TCFD Content Index!B13:C13", cells("TCFD Content Index", ["B13", "C13"]))]},
        {"id": 4, "topic": "Climate transition plan", "sources": [
            source("P9", "ESG Report PDF p. 9", paragraph(9, "RioCan’s Climate Strategy", "Managing Climate Risk")),
            source("P10", "ESG Report PDF p. 10", initiatives[:1650]),
            source("C16-19", "Supplement, Climate!A16:C19", cells("Climate", ["A16", "B16", "C16", "B17", "C17", "C18", "A19", "B19", "C19"]))]},
        {"id": 5, "topic": "Process to identify, assess, and manage climate risks", "sources": [
            source("P9", "ESG Report PDF p. 9", risk),
            source("T14-16", "Supplement, TCFD Content Index!B14:C16", cells("TCFD Content Index", ["B14", "C14", "B15", "C15", "B16", "C16"]))]},
        {"id": 6, "topic": "Scope 1 and Scope 2 GHG emissions", "sources": [
            source("C22", "Supplement, Climate!A22", cells("Climate", ["A22"], 700)),
            source("C37-41", "Supplement, Climate!B37:F41", cells("Climate", ["B37", "D37", "F37", "A39", "B39", "F39", "A40", "B40", "F40", "A41", "B41", "F41"]))]},
        {"id": 7, "topic": "Scope 3 GHG emissions", "sources": [
            source("C8", "Supplement, Climate!A8", cells("Climate", ["A8"], 420)),
            source("C33", "Supplement, Climate!A33", cells("Climate", ["A33"], 500)),
            source("C37-42", "Supplement, Climate!B37:F42", cells("Climate", ["B37", "D37", "F37", "A42", "B42", "F42"]))]},
        {"id": 8, "topic": "Climate-related targets and progress against them", "sources": [
            source("C16-19", "Supplement, Climate!A16:C19", cells("Climate", ["A16", "B16", "C16", "B17", "C17", "C18", "A19", "B19", "C19"])),
            source("C37-42", "Supplement, Climate!B37:F42", cells("Climate", ["B37", "D37", "F37", "A39", "B39", "F39", "A40", "B40", "F40", "A41", "B41", "F41", "A42", "B42", "F42"]))]},
        {"id": 9, "topic": "Real-estate industry metrics: energy, water, and tenant sustainability", "sources": [
            source("E45", "Supplement, Environment!A45:G45", cells("Environment", ["A45", "B45", "C45", "D45", "E45", "F45", "G45"])),
            source("E67", "Supplement, Environment!A67", cells("Environment", ["A67"])),
            source("E159", "Supplement, Environment!A159", cells("Environment", ["A159"])),
            source("E168", "Supplement, Environment!A168:G168", cells("Environment", ["A168", "B168", "C168", "D168", "E168", "F168", "G168"]))]},
        {"id": 10, "topic": "CSSB proposed GHG measurement framework amendment versus RioCan disclosure", "sources": [
            source("G", "CSSB official in-brief, May 20, 2026; proposal", "CSSB proposes a conditional exception allowing an entity to use a GHG measurement framework other than the GHG Protocol only if a jurisdictional authority or stock exchange requires another method, and only for the affected part of the entity. The proposed effective date is January 1, 2028; it is not a final current obligation."),
            source("C22", "Supplement, Climate!A22", cells("Climate", ["A22"], 700))]},
    ]

    saved = json.loads(OUT.read_text()) if OUT.exists() else {"model": MODEL, "batches": []}
    done = {x["batch"] for x in saved["batches"]}
    for batch, subset in (("1-5", cases[:5]), ("6-10", cases[5:])):
        if batch in done:
            continue
        prompt = (
            "You are an independent second reader of public RioCan evidence. You have not seen the first model's answers. "
            "For cases 1-9, the comparison corpus is ONLY the provided excerpts from RioCan's 2026 ESG Report and "
            "2026 ESG Supplement (2025 data). Do not treat an index pointer to the Annual Report as the underlying disclosure. "
            "For each topic, choose Covered when the provided excerpts contain clear direct topic evidence; Partial when "
            "some evidence exists but an important topic element is unestablished; Gap when no relevant evidence is in "
            "the excerpts; Insufficient evidence when excerpt selection is too narrow to judge. These are evidence "
            "screening labels, never compliance conclusions. Missing excerpts do not prove RioCan omitted information. "
            "For case 10, use Review needed, No immediate action, or Insufficient evidence. Its guidance is a proposal "
            "with conditional applicability; do not assume RioCan meets the condition. Cite only source IDs supplied "
            "within each case. Give a brief reason and one important limitation. Return only JSON with cases array, "
            "each object having id, status, reason, source_ids, limitation.\n\n"
            + json.dumps(subset, ensure_ascii=False)
        )
        body = {"model": MODEL, "temperature": 0, "max_tokens": 2600,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}]}
        resp = post_openrouter(OPENROUTER_URL, body, waits=())
        if resp.status_code == 400:
            body.pop("response_format")
            resp = post_openrouter(OPENROUTER_URL, body, waits=())
        if resp.status_code != 200:
            raise RuntimeError(f"OpenRouter HTTP {resp.status_code}: {resp.text[:300]}")
        answer = resp.json()
        raw = answer["choices"][0]["message"]["content"]
        parsed = json.loads(raw)
        got = parsed.get("cases", [])
        if {x.get("id") for x in got} != {x["id"] for x in subset}:
            raise ValueError(f"Incomplete second opinion for batch {batch}")
        for item in got:
            valid = {s["id"] for c in subset if c["id"] == item["id"] for s in c["sources"]}
            if not set(item.get("source_ids", [])) <= valid:
                raise ValueError(f"Unrecognized source ID in case {item['id']}")
        saved["batches"].append({"batch": batch, "cases": got, "usage": answer.get("usage", {})})
        OUT.write_text(json.dumps(saved, indent=2, ensure_ascii=False) + "\n")
        print(f"Saved batch {batch}; usage: {answer.get('usage', {})}")
    print(f"Second opinion saved: {OUT}")


if __name__ == "__main__":
    main()
