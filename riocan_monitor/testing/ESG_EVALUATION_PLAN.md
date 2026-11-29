# ESG guidance comparison evaluation

The existing 147-record test set measures news relevance. It does not establish the accuracy of the ESG guidance comparison. Keep this evaluation separate.

**2026-11-29 status:** A 20-case development set and five-case holdout have been run with official public sources; see [ESG_ACCEPTANCE_REPORT.md](ESG_ACCEPTANCE_REPORT.md). Source-stage expectations and citation addresses were checked, and a second AI model read selected excerpts. No qualified independent expert has labelled the full set, so these results remain structural and source-support checks, not a verified ESG finding-accuracy rate. The user does not need to perform an expert review to operate the screening dashboard.

The first offline review packet is `testing/ESG_REVIEW_PACKET.md`: one live CSSB comparison and nine baseline topics. It preserves the AI suggestions, source links and blank reviewer decisions. Reviewing it does not use OpenRouter. Do not count its items as labelled benchmark cases until a person has checked the sources and recorded a decision.

## Cases to label

Collect at least 20 dated, official CSSB, ISSB, OSC or GRESB updates. Include substantive changes, proposals, conditional provisions, routine announcements and items about other industries. Preserve each source URL, publication date, exact passage and the version read. Include RioCan's ESG Report and Supplement locations that a reviewer considers relevant. Do not treat a missing top-ranked passage as proof of a gap.

Only run these cases through Live mode after the source list and expected labels have been reviewed. A substantive case normally uses two OpenRouter chat calls (change extraction and comparison), plus a cached embedding for its retrieval query; routine items normally use one chat call. Replaying unchanged cases should use the saved comparison cache. Keep this optional benchmark separate from the class's required 100+ news-relevance records.

For every case, have a person record:

1. Whether the source contains a concrete disclosure-guidance change.
2. Whether it is a proposal, final guidance, routine item or unclear.
3. Whether and why it might apply to a Canadian retail-property REIT.
4. The RioCan PDF page or workbook cells that support the comparison, if any.
5. The expected screening suggestion: Review needed, No immediate action or Insufficient evidence.

Keep the original labels and an untouched holdout group when revising prompts or retrieval. If two reviewers disagree, preserve both notes and resolve the case before using it as a benchmark.

## Measures to report

- **Change extraction:** share of cases where the tool identifies the correct change and proposal/final stage.
- **Evidence retrieval:** share of applicable cases where a reviewer-approved RioCan passage appears among the retrieved passages.
- **Citation validity:** share of displayed citations that point to a passage supporting the explanation.
- **Finding accuracy:** agreement with reviewed screening suggestions, including false “Review needed” alerts and missed review items.
- **Reliability and cost:** completed cases, source failures, OpenRouter failures, time and token use per case.

Do not present the 147-record news relevance score as an ESG checker accuracy score. The prepared CSSB example is one demonstration case, not a measured benchmark.
