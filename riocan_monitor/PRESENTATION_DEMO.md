# ESG checker presentation run sheet

## Before the presentation

1. Start the app with `sh run_mac.sh` (Mac/Linux) or `run.bat` (Windows). Use Python 3.11 or newer.
2. Open the **ESG review** workspace in **Sample** mode. It offers two prepared guidance comparisons and a dated replay of the November 29 live baseline. These displays make no AI calls; identify the baseline as a saved result.
3. If using **Live** mode in a clean copy, configure `OPENROUTER_API_KEY` in a local `.env` file. The ZIP includes the existing document embedding index, so do not rebuild it unless the source documents change. A complete live check uses OpenRouter calls; run one only if you need fresh findings. The key must never appear in the ZIP, slides or screen recording. The working project already has a saved live baseline result.
4. Open the [GRESB 2026 Standard update](https://cdn.svc.gresb.com/gresb-prd-public/2025/Foundation/Real_Estate_Standard_2026_Updates.pdf), RioCan's 2026 ESG Report, and its ESG Supplement in advance. The GRESB change appears under **Technical Refinements · Reclassification of GHG Scope**.
5. For an AI-only class demo, leave **Reviewer status: Not reviewed** and describe the results as screening suggestions. The dashboard checks that cited RioCan pages and workbook cells exist; it does not certify their meaning. `testing/ESG_FAST_REVIEW.md` and `testing/SECOND_AI_OPINION.md` document the earlier two-document screen; the 9/10 second-model agreement applies to that earlier result. The current Live baseline additionally uses linked Annual Report passages.

## Suggested two-minute walkthrough

1. Explain the question: “When environmental reporting guidance changes, which RioCan disclosure should a sustainability analyst review?”
2. In **Sample** mode, leave **Prepared GRESB 2026 scope update** selected and click **Compare guidance**.
3. Open the GRESB source. Explain that its 2026 Standard moves emissions from **landlord-controlled tenant spaces** from Scope 3 to Scopes 1–2 and asks affected participants to reclassify current and prior-year GRESB figures.
4. Show RioCan's linked evidence: ESG Report p. 3 confirms GRESB participation; ESG Supplement Climate!A22 describes an operational-control GHG boundary; Climate!A33 describes downstream-leased Scope 3 methodology. The dashboard says **Review needed** because these public passages do not reveal whether RioCan has affected tenant spaces or how its asset-level GRESB submission classified them.
5. Show **Reviewer status: Not reviewed**. Explain that a RioCan specialist could use this field later; the class demo makes no claim of expert approval.
6. Open **Climate baseline**, then in **Baseline view** select **Saved live screen · November 29, 2026**. Open **Governance** to show how the Annual Report supplies Board and management passages missed by the earlier two-document screen. Open **Climate transition plan** to show a remaining Partial topic. Explain that “Topic evidence found” means relevant text was located, not that RioCan fully meets CSDS 2.

## Optional live walkthrough

1. Choose **Live** mode, then select **2026-05-20 · Proposed amendments to CSDS 2: GHG emissions disclosures**. This is the official CSSB page verified for the demo; the app fetches it again on comparison.
2. Click **Compare guidance**. The November 28, 2026 test selected the conditional proposal for using an alternative GHG measurement framework when a jurisdiction or stock exchange requires it. It cited RioCan's 2026 ESG Report p. 2 and ESG Supplement Climate!A22 and Climate!A8. It marked **Review needed** because applicability to RioCan was unverified. The model can choose a different substantive proposal on another run.
3. The saved Live nine-topic baseline refreshed on November 29 includes the Annual Report passages linked by RioCan's TCFD index. It now shows **seven topics with evidence found and two with partial topic evidence**. The five governance, strategy and risk-process topics were re-screened; four unchanged metrics/industry statuses were carried forward from November 28. Source-checked wording now cites the numeric Scope 1/2, energy and water rows directly. The scenario label indicates scenario evidence, not a complete assessment of strategic resilience. These labels are AI screening suggestions, not measured accuracy or compliance findings.
4. The Live guidance list also includes the official GRESB 2026 Standard PDF with its scope-reclassification section selected. It can be read by the app, but comparing it afresh uses OpenRouter credits. The prepared GRESB example is sufficient for an offline presentation.

## Claims to make carefully

- The checker is a screening aid. It does not determine legal compliance or a final reporting obligation.
- Sample mode replays clearly labelled, dated examples. The prepared GRESB comparison is a source-based demonstration, not a fresh model output or a finding that RioCan classified emissions incorrectly. Live mode fetches a monitored official source and uses OpenRouter. A separate live comparison was successfully run in this workspace on November 28, 2026 against the CSSB's May 20 proposal; AI wording may vary on another run.
- The 147-record test set evaluates the broader news relevance workflow. It is not an accuracy result for ESG gap detection.
- A PDF page or workbook cell is a location to inspect, not proof that every element of a standard is met.

## If a live source is unavailable

Stay in Sample mode and identify it as a prepared demonstration. Show the source links and the reviewer workflow. Do not switch to a fabricated “live” result.
