# Standalone public-data release plan

**Target:** a ZIP dashboard a RioCan employee can install and use for **public-source ESG guidance screening** without RioCan giving the project private data, a sponsor, or access to internal systems. It must show the official update, closest public RioCan disclosure, uncertainty, and a practical question to investigate. It must never present a screening label as a compliance or legal conclusion.

The class documents require the zipped folder and setup instructions, and say a hosted link is optional in addition to the ZIP. They set assignment requirements; they do not determine RioCan's reporting obligations or approve the tool for an internal disclosure process. In April 2025, the [Canadian Securities Administrators said](https://www.securities-administrators.ca/news/csa-updates-market-on-approach-to-climate-related-and-diversity-related-disclosure-projects/) they had paused work on a new mandatory climate-disclosure rule and described CSSB standards as a voluntary framework. The dashboard must distinguish framework guidance from binding rules and recheck this status from official sources.

## Release gates we can complete independently

| Gate | Work | Proof before release |
|---|---|---|
| 1. Public-source boundary | Use only official guidance and public RioCan documents. Record source URL, publication date, version/read date, reporting period, and whether an item is proposed or final. | A user can open the original guidance and RioCan passage for every comparison; stale or unavailable sources are marked. |
| 2. Honest results | Keep “topic evidence found,” “partial,” and “review needed” as research triage labels. Make missing retrieval distinct from a confirmed omission. Show uncertainty and any second-opinion disagreement. | No result claims RioCan is compliant, non-compliant, or obliged to act solely from an AI output. Material claims have source support. |
| 3. Evaluation | Create a public, reproducible ESG test set that includes proposals, final updates, routine news, irrelevant industries, missing passages, and ambiguous applicability. Source-check expected answers separately from the model being tested. | Report retrieval success, claim/citation support, missed review items, false alerts, stage accuracy, failures, and cost on a held-out set. The 147-record **news** test and ten-case AI agreement are not ESG accuracy measures. |
| 4. Standalone operation | Make startup and fresh-source checks clear on a clean computer; pin dependencies; handle source/API failures without silent success; back up local results; record model/version, timestamp, and spend; keep credentials out of the ZIP. | A clean-install trial completes the public-data workflow, or clearly tells the user which optional key or network access is required. The offline snapshot remains available without credits. |
| 5. Release and handoff | Package a working ZIP, short operator guide, known-limitations page, and dated test report. | A recipient can repeat the walkthrough and understand which results are cached, which are fresh, and what the tool can and cannot decide. |

## Current state

- The ESG Report, Supplement, and linked Annual Report passages are indexed; the saved baseline resolves 36 cited RioCan locations. Two prepared guidance examples work offline. These are demonstrations, not a measured operational accuracy result.
- A [dated Live GRESB smoke test](testing/ESG_LIVE_SMOKE_TEST.md) completed on 2026-11-29: the official PDF was extracted, the change was compared against RioCan's public disclosures, and all three cited RioCan locations resolved. This is one case, not an ESG accuracy score.
- The [ESG acceptance report](testing/ESG_ACCEPTANCE_REPORT.md) now covers 20 development cases and five untouched holdout cases, including proposals, final updates, routine announcements and one out-of-scope social change. The holdout exposed a duplicate-update stage error in a methodology-insights article. A second AI reading helps surface questionable outputs but is not expert ground truth.
- Live AI comparison currently requires a local OpenRouter key in `.env`; the distributable ZIP intentionally excludes that secret. Without a key, Sample mode and the new public-disclosure keyword search work, but fresh **AI** comparisons do not. A recipient can still investigate a new guidance topic by pasting its wording into the no-AI search and opening the returned RioCan source passages.
- The app runs on localhost with local SQLite/JSON state and no login. That fits a single-user ZIP. A public hosted service would require extra access, abuse, cost, and storage controls.
- A fresh Python 3.12 environment installed the pinned packages and a clean ZIP opened without a key or database. Windows startup has not been executed on Windows. The [operator guide](OPERATE_ESG_CHECKER.md) covers setup, direct official-URL checks, source refresh, and error handling.
- The citation audit checks addresses and nonempty content only. It cannot determine whether a passage supports a full standard requirement. An AI-only evaluation can improve the screen but cannot turn it into certified compliance advice.

## External dependency that cannot be bundled away

Fresh LLM analysis requires a paid or hosted model. The student's OpenRouter key will not go in a shared ZIP. A recipient can use their own key, a separately funded hosted backend can hold one, or the dashboard can provide a clearly labelled no-AI evidence search. All AI calls in the final tool use OpenRouter, as required by the course. Private RioCan data remains outside this release.

## Optional future internal adoption

If RioCan later chooses to rely on the tool inside a reporting workflow, its disclosure and IT owners would need to approve applicable standards, private-data handling, access controls, and decisions. That is **not** a prerequisite to shipping the standalone public-data screening dashboard above.
