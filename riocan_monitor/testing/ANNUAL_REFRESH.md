# Live baseline refresh for the RioCan presentation

**November 29, 2026.** The ESG checker now follows the 2026 ESG Supplement's TCFD index to selected passages in RioCan's 2025 Annual Report. The [Annual Report, PDF pp. 70–71](https://s29.q4cdn.com/937534249/files/doc_financials/2025/q4/REI-Q4-2025-Report-to-Unitholders.pdf#page=70) describes Board and management roles, climate risk processes, and physical and transition scenarios. [PDF p. 111](https://s29.q4cdn.com/937534249/files/doc_financials/2025/q4/REI-Q4-2025-Report-to-Unitholders.pdf#page=111) describes possible business and financial effects. These passages explain why the earlier two-document screen was incomplete on some topics.

| Topic | Earlier live screen | Refreshed live screen | What changed |
|---|---|---|---|
| Governance | Partial | Covered | Direct Board, committee, and management descriptions now cited. |
| Business effects | Partial | Covered | Annual Report strategy and business-risk effects now cited. |
| Scenario analysis | Partial | Covered | Physical and transition scenario descriptions now cited; full strategic resilience remains an interpretation caveat. |
| Transition plan | Partial | Partial | Targets and initiatives appear, but a consolidated plan is not established by the selected passages. |
| Risk process | Covered | Covered | Annual Report adds enterprise-risk integration evidence. |
| Scope 1/2, Scope 3, targets, industry metrics | Covered, Covered, Covered, Partial | Same labels | Carried forward from November 28 because their source corpus was unchanged. Scope 1/2 and industry explanations were corrected directly from workbook cells. |

The current dashboard shows **7 topics with evidence found and 2 with partial topic evidence**. It resolves **36 of 36** cited PDF pages and workbook locations. The page/cell audit checks that a location exists, not whether the interpretation satisfies a standard. No human reviewer sign-off or compliance decision has been recorded.

The Scope 1/2 explanation now cites [Climate!A37:G41](https://s29.q4cdn.com/937534249/files/doc_downloads/2026/06/15/RioCan-2026-ESG-Supplement.xlsx), including the 2025 values: Scope 1 **8,275 tCO2e**, Scope 2 market-based **4,691 tCO2e**, and Scope 2 location-based **5,099 tCO2e**. The industry explanation now cites Environment!A45:G45 for **2025 interior energy consumption, 871,208 MWh** (65.2% data coverage), Environment!A168:G168 for **water consumption, 2,681,190 m³** (78.3% coverage), and Environment!A67/A159 for metrics RioCan says are not reported or tracked. These are source checks of the saved wording; the model statuses were retained.

Five topic-model calls were made to refresh the affected rows. The other four topic-model calls were avoided. The run reused the bundled document index and made no index rebuild. The provider cost for this refresh was not captured. The pre-edit output is saved in [annual_refresh_raw.json](annual_refresh_raw.json); the displayed result is `data/last_gap_check.json` in the working copy.
