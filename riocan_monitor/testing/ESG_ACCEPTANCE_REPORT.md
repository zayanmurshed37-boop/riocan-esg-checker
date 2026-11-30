# ESG checker release checks — 2026-11-29

## What was tested

The standalone dashboard was checked against **25 dated official-source cases** recorded in [`esg_acceptance_cases.json`](esg_acceptance_cases.json): 20 development cases (GRESB, ISSB/IFRS and CSSB changes, proposals and routine items) and five untouched holdout cases (including an OSC routine announcement and a public-sector survey). The source preflight, model outputs, cited locations, and second-model notes are preserved in the adjacent JSON files. This set tests screening behavior; it does not determine RioCan's legal obligations.

| Check | Development set | Untouched holdout |
|---|---:|---:|
| Cases completed | 20/20 | 5/5 |
| Publisher stage matched the source-based expectation | 20/20 | 4/5 |
| Cited RioCan locations resolved in bundled documents | 50/50 | 9/9 |

The one holdout stage miss was a [GRESB methodology-insights article](https://www.gresb.com/insights/2026-standard-methodology-insights/): it explained an already approved scope reclassification, and the checker treated that explanation as a fresh final update. The suggested question was conditional and cited public RioCan passages, but it could duplicate the alert from the actual Standard update. This remains a known limitation, not a corrected holdout result.

The development set was used to repair PDF section extraction and tune finding thresholds, so its 20/20 stage result is **not** out-of-sample accuracy. The five holdout cases were run once with the final prompts. A location resolving proves that the link or cell exists; it does not prove that it supports every interpretation in the explanation.

## Independent second AI reading

`esg_second_audit.py` sent the official excerpt, the first model's output, and shortened cited RioCan passages to a second OpenRouter model (`openai/gpt-4.1-mini`). The second model flagged the GRESB net-zero target case's “Review needed” label as debatable because the cited disclosures do not establish adoption of the new asset-level fields. That is the question the finding asks a user to investigate, so the label remains a screening suggestion. The audit also called one citation set unsupported where the first answer explicitly said the passages describe current practice but **do not** establish adoption of new development reporting. These disagreements are retained in `esg_second_audit.json` rather than counted as verified errors or approvals.

The second model saw excerpts, not full official documents. Its own flags were sometimes inconsistent on routine and out-of-scope cases; it is an additional issue finder, **not** an expert ground truth or a compliance accuracy score.

## Cost and reliability

- The current saved 25-case outputs record approximately **US$0.0128** of OpenRouter usage. The current second-audit batches record approximately **US$0.0115**. Earlier prompt-development runs and any retries are additional; these figures are not an account-wide spend total.
- Source-only preflight, Sample mode, and public-disclosure keyword search use no OpenRouter credits. The acceptance runner saves each completed case and skips unchanged source text/model/prompt combinations on replay.
- A clean Python 3.12 environment installed the pinned packages, and a fresh ZIP extraction opened the dashboard in Sample mode without a key or local database. The Windows launcher was reviewed for Python-version and install-failure handling, but was not executed on Windows.
- All **19 focused code tests** passed. The additional regression test runs the Sample update pipeline with network requests, AI calls and embeddings blocked. The update button loaded eight saved items with zero source errors in Streamlit AppTest; the prepared GRESB comparison also opened without a network request. Sample analysis now skips article downloads, and the Digest tab displays the current 0–3 relevance scale.
- The fixed ZIP was extracted into a temporary folder and passed all 19 tests, the Sample update button and prepared GRESB comparison with network access blocked. This repeat used the already installed Python 3.12 dependencies; it was not another fresh dependency installation or a Windows trial. No paid AI comparisons were rerun for this fix.

## Operating boundary

This release is ready for **local public-data ESG screening**. It is not a RioCan-approved disclosure system, a source of legal advice, or proof that every relevant public disclosure was found. Fresh AI checks require the operator's own OpenRouter key. The bundled RioCan source files are dated; a newer report or supplement requires an explicit index refresh. Use the [operator guide](../OPERATE_ESG_CHECKER.md) for startup, source updates, and result interpretation.

## Workspace UI refresh — November 29, 2026

The dashboard now uses sidebar workspaces instead of a row of tabs. ESG review separates guidance comparison, climate baseline and disclosure search; evidence, suggested follow-up and local review notes have dedicated panels. Updates uses summary metrics, a compact filter bar and shorter queue headings. Portfolio separates regions/properties, tenants and source documents. Model details and source hashes remain available in expandable sections.

All **21 tests** passed: the 19 source/screening regression tests and two offline dashboard workflow tests. The latter exercise all six workspaces, the three ESG views, portfolio views, news search/sorting, no-network Sample updates, public evidence search, saved review notes and the direct-URL form. The redesigned screens were also inspected in a desktop browser. No fresh paid AI calls were needed for the UI work. Windows execution remains untested.
