# ESG Live comparison smoke test — 2026-11-29

## Case

- Official source: [GRESB 2026 Real Estate Standard Updates](https://cdn.svc.gresb.com/gresb-prd-public/2025/Foundation/Real_Estate_Standard_2026_Updates.pdf), “Reclassification of GHG Scope” (PDF p. 9).
- Change in source: landlord-controlled tenant-space energy emissions move from Scope 3 to Scopes 1–2 for affected GRESB reporting assets. The source says affected participants reclassify both current and previous reporting years in 2026 submissions.
- RioCan documents searched: public 2026 ESG Report, 2026 ESG Supplement (2025 data), and selected linked Annual Report passages.

## Observed Live result

- Source fetched and PDF text extracted; stage classified **Final**.
- The comparison returned **Review needed**, conditional on RioCan participating in GRESB and having affected assets. It explicitly described this as a benchmark update, not a legal requirement.
- Three RioCan citations resolved in the bundled documents: ESG Supplement Climate!A22 (operational-control boundary), Climate!A33 (Scope 3 downstream-leased methodology), and Climate!B17:C17 (Scope 3 target).
- The official source paragraph supports the extracted reclassification. The cited RioCan passages support the description of its current public methodology; they do not establish asset-level reclassification in a GRESB submission.
- One earlier model response used the misleading word “binding” for RioCan. The comparison prompt was revised and the case rerun; the corrected response did not make that claim.

## Limit

This is **one end-to-end case**, not an ESG accuracy rate. It does not prove that every official update is extracted correctly, that all relevant RioCan evidence is retrieved, or that the finding is right in ambiguous cases. The next release gate is a broader dated ESG test set, including proposals, routine items, unrelated industries and cases with missing evidence. The public source and RioCan citations must be checked independently of the model under test.
