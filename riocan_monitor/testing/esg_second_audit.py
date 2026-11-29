"""Second-model source-support audit of the public ESG acceptance results.

Run from riocan_monitor/: python testing/esg_second_audit.py
Uses OpenRouter only for batches not already saved in esg_second_audit.json.
"""
import json
import sys
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analyzer import post_openrouter  # noqa: E402
from config import OPENROUTER_URL  # noqa: E402
from riocan_docs import cite, load_passages  # noqa: E402

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "esg_acceptance_results.json"
OUT = HERE / "esg_second_audit.json"
MODEL = "openai/gpt-4.1-mini"
AUDIT_PROMPT_VERSION = "2026-11-29-finding-rubric-2"


def save(value):
    temporary = OUT.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(OUT)


def audit_inputs():
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    passages = load_passages()
    by_label = {}
    for passage in passages:
        by_label.setdefault(cite(passage), []).append(passage["text"])
    cases = []
    for case_id, record in sorted(data["cases"].items()):
        if "stage" not in record:
            continue
        result = record["comparison"]
        evidence = [{"label": ref["label"], "text": " ".join(by_label.get(ref["label"], []))[:700]}
                    for ref in result.get("evidence_refs", [])]
        cases.append({"id": case_id, "source_excerpt": record["guidance"].get("source_excerpt", "")[:1100],
                      "stage": record["stage"], "change": record["guidance"]["change"],
                      "finding": record["finding"], "applicability": result["applicability"],
                      "explanation": result["explanation"], "evidence": evidence})
    return cases


def main():
    cases = audit_inputs()
    saved = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {"model": MODEL, "batches": []}
    current_batches = {",".join(case["id"] for case in cases[offset:offset + 5])
                       for offset in range(0, len(cases), 5)}
    saved["batches"] = [batch for batch in saved["batches"] if batch["ids"] in current_batches]
    done = {x["ids"]: x.get("input_sha256") for x in saved["batches"]}
    for offset in range(0, len(cases), 5):
        subset = cases[offset:offset + 5]
        ids = ",".join(case["id"] for case in subset)
        input_text = AUDIT_PROMPT_VERSION + json.dumps(subset, ensure_ascii=False, sort_keys=True)
        input_sha256 = hashlib.sha256(input_text.encode()).hexdigest()
        if done.get(ids) == input_sha256:
            print(f"Reused audit batch {ids}", flush=True)
            continue
        prompt = (
            "Independently audit these public-source ESG screening outputs. You have the official source excerpt "
            "and cited RioCan passage excerpts, not the full documents. Do not decide legal compliance. "
            "For each case, determine whether the stage and change are supported by the official excerpt; "
            "whether the cited RioCan excerpts support the explanation; whether applicability implies an "
            "unestablished legal duty or ignores an important condition; and whether the screening finding "
            "is defensible given this limited evidence. Use these meanings: Review needed is a plausible "
            "environmental follow-up, Insufficient evidence is appropriate when adoption or asset scope is "
            "unestablished, No immediate action is appropriate for unrelated or deferred changes, and Outside "
            "current screen is appropriate for a purely social change. Mark duty_or_scope_issue true only if "
            "the OUTPUT itself asserts an unsupported duty or fails to flag an out-of-scope change; do not mark "
            "it true merely because the source is social or applicability is conditional. A citation can "
            "support a description of current practice while the explanation correctly says adoption of "
            "the new update is unproven. Flag concrete defects, not missing proof the output did not claim. "
            "Return only JSON with a cases "
            "array. Each object: id, stage_supported (boolean), change_supported (boolean), "
            "citation_support (supported|partial|unsupported|none), duty_or_scope_issue (boolean), "
            "finding_defensible (boolean), issue (one short sentence). Be conservative: a cited passage "
            "can support a description of current practice without proving that RioCan adopted a new rule.\n\n"
            + json.dumps(subset, ensure_ascii=False)
        )
        body = {"model": MODEL, "temperature": 0, "max_tokens": 2500,
                "response_format": {"type": "json_object"},
                "messages": [{"role": "user", "content": prompt}]}
        response = post_openrouter(OPENROUTER_URL, body, waits=())
        if response.status_code == 400:
            body.pop("response_format")
            response = post_openrouter(OPENROUTER_URL, body, waits=())
        if response.status_code != 200:
            raise RuntimeError(f"OpenRouter HTTP {response.status_code}: {response.text[:200]}")
        payload = response.json()
        answer = json.loads(payload["choices"][0]["message"]["content"])
        got = answer.get("cases", [])
        if {x.get("id") for x in got} != {x["id"] for x in subset}:
            raise ValueError(f"Incomplete second audit batch {ids}")
        saved["batches"] = [batch for batch in saved["batches"] if batch["ids"] != ids]
        saved["batches"].append({"ids": ids, "input_sha256": input_sha256,
                                 "cases": got, "usage": payload.get("usage", {})})
        save(saved)
        print(f"Audited {ids}; cost USD {payload.get('usage', {}).get('cost', 'unknown')}", flush=True)
    save(saved)


if __name__ == "__main__":
    main()
