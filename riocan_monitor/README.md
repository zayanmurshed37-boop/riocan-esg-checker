# RioCan Intelligence Monitor

Checks public sources every day, finds what is new, explains why it matters to RioCan, and shows it on a dashboard organised by **checker** (type of news) and **region**.

For the ESG tool's day-to-day workflow, read the [ESG operator guide](OPERATE_ESG_CHECKER.md). For tested behavior and limits, read the [ESG acceptance report](testing/ESG_ACCEPTANCE_REPORT.md).

**Team:** Yiming Zhu (student number 1010217427) and Zayan Murshed (student number to be added).

## Quick start (5 minutes)
1. Unzip the folder anywhere (e.g. the Desktop).
2. Install Python 3.11 or newer from https://www.python.org/downloads/ (Windows: tick **"Add Python to PATH"**).
3. **Windows:** double-click **`run.bat`**. **Mac:** open Terminal in this folder and run `sh run_mac.sh`. The first start installs the packages (1–2 minutes), then the dashboard opens at http://localhost:8501.
4. Without an API key, use **Sample** mode. In **ESG review → Guidance comparison**, replay the dated November 29 live screen or paste new guidance wording into **Search RioCan's public disclosures** to find source passages without an AI call.
5. Only if you need a fresh Live run, copy `.env.example` to `.env` and add your OpenRouter key after `OPENROUTER_API_KEY=`. Never share or submit `.env`. Live checks use credits and need network access.

In Live mode, **Enter an official guidance URL** lets you check one new CSSB, IFRS/ISSB, OSC or GRESB page or PDF directly. A section heading focuses a multi-update PDF. This avoids running the broader news monitor for a single ESG question.

The ZIP contains RioCan's public source files, the embedding index and a dated saved live ESG screen in `sample_data/`. It does not contain the local `.env` key, local reviewer state or the working copy's `data/last_gap_check.json`.

## Workspace layout

The sidebar opens **ESG review**, **Updates**, **Municipal activity**, **Portfolio**, **Digest**, and **Validation**. ESG review has separate views for **Guidance comparison**, **Climate baseline**, and **Disclosure search**. Use **Compare guidance** to open the evidence and follow-up panels; source text, document hashes and model details are under **Source verification & analysis details**. The dashboard starts in Sample mode, even when a key is configured.

## What it monitors (sources.json)

| Checker | Sources | AI needed? |
|---|---|---|
| ESG & disclosure standards | **Primary:** CSSB news, ISSB/IFRS news feed, OSC news releases (its RSS feed, with the news page as fallback), GRESB news and updates. **Secondary:** news on CSA, OSC, ISSB, GRESB, SBTi, CDP (the CSA website blocks automated downloads, so CSA is covered through news search) | Yes |
| Revisions to existing documents | 4 official CSSB pages (project list, effective dates, documents for comment, overview) and by-law pages (Toronto development charges, Zoning By-law 569-2013, building by-law / permit regulations and property tax rates; Mississauga development charges; Calgary off-site levy; Ottawa's page refuses automated downloads, so Ottawa development-charge news comes through its council agendas) re-read every run and compared line by line with the saved copy | Yes (only when a page changed) |
| Policy & incentives | **Primary:** Government of Canada news API (ECCC, NRCan, Finance, Housing, Competition Bureau). **Secondary:** news on NRCan, ECCC, Save on Energy, Canada Gazette | Yes |
| Industry bodies | REALPAC, BOMA, ULI, NAIOP news | Yes |
| Peer REITs | Choice, SmartCentres, CT REIT, Crombie, Allied, Kimco, Federal Realty | Yes |
| Tenants | **Primary:** tenant press releases (newswire.ca company pages: the tenants' own releases, one parser for all instead of a separate RSS feed per tenant). **Secondary:** news naming RioCan's top 30 tenants or their brands | Yes |
| Regional retail & planning | One news search each for GTA, Ottawa, Calgary, Edmonton, Vancouver, Montreal | Yes |
| Planning & council | **Primary:** Toronto development applications (Open Data: rezoning, site plan, subdivision); council and planning committee agendas (eSCRIBE) for Calgary, Ottawa, Edmonton, Mississauga and Whitby (Burlington's meeting site refuses automated requests); a code filter sends only planning, tax and levy items on a RioCan street or area (or city-wide) to the AI | Yes |
| Municipal permits | Toronto, Calgary, Edmonton open-data building permits within ~1 km of a RioCan property; a permit whose status changes (e.g. Application On Hold → Permit Issued) comes back as an updated record | **No** |
| ESG Gap Checker | A monitored official guidance update vs RioCan's ESG disclosures, plus a baseline screen of 9 CSDS 2 topics against the ESG Report, ESG Supplement and linked Annual Report passages | Yes (Live); two prepared examples in Sample mode |

Not yet covered (limitations): Burlington council agendas and Ottawa's development-charge page (both refuse automated requests, HTTP 403; not bypassed), Ottawa permits (monthly Excel files), Mississauga/Burlington permits and Durham applications (ArcGIS), and municipal sources for Vancouver and Montreal. Every item is labelled Primary (official or company source) or Secondary (media). Live downloads wait at least 60 seconds between requests to the same server; Sample mode is available for a quick demo.

**Dashboard:** each update shows headline, link, date, summary, relevance score (0–3) with explanation, and Primary/Secondary. Search, quick filters (alerts, primary only, tenants, revised, last 7 days) and a Filters menu (checker, region, source, topic, minimum score, sort by relevance or newest first).

## RioCan data used (all official or from RioCan's own website)
- **RioCan's property schedule** (169 rows: name, city, ownership, NLA, major tenants, % leased) parsed from the 2026 AIF by `parse_aif.py` (`sample_data/aif_properties.json`), linked to addresses and **coordinates** from RioCan's leasing website (159 properties, `sample_data/properties.json`); properties not on the leasing website get coordinates from OpenStreetMap (`geocode.bat`)
- **Region weights**: % of fair value by region, RioCan Supplemental Information Q3 2026, p. 2 (`regions.py`)
- **Top 30 tenants** with rent share, locations, NLA, lease term and brands: Q3 2026 Report to Unitholders p. 13 (`sample_data/tenants.json`); names our team added are labelled separately
- **RioCan documents for RAG** (`build_index.bat` downloads the official documents and embeds them): 2026 ESG Report, 2026 ESG Supplement (Excel workbook), 2025 Annual Report, 2026 AIF, Q3 2026 Report to Unitholders, Q3 2026 financial Supplemental. **The local data is embedded too**: one passage per property (address, coordinates, ownership, major tenants, % leased) and one per top-30 tenant, so RAG can return them as evidence
- **ESG disclosures**: the report is `data/riocan_esg_report.pdf` and the supplement is `data/docs/RioCan-2026-ESG-Supplement.xlsx`. The workbook's Climate, Environment, Governance, SASB and TCFD rows are indexed with sheet and cell locations.

## ESG guidance comparison

The **ESG review** workspace offers two prepared comparisons: a 2026 GRESB Real Estate Standard update about GHG scope classification, and a CSSB proposal on GHG disclosures. Both are dated, source-linked demonstrations and make no OpenRouter call. It also lets a reviewer select a relevant official update saved by the monitor, including a focused GRESB PDF section. In Live mode, it reads the official HTML or PDF, extracts one concrete disclosure-guidance change, retrieves passages from both RioCan ESG documents, and asks OpenRouter for a screening suggestion with source references. An unchanged live comparison is cached, so repeating it does not call the AI again. A result can be saved as Not reviewed, Needs follow-up, Confirmed action or Dismissed. Review status is stored locally in `data/guidance_reviews.json`.

The same tab also has **Search RioCan's public disclosures**. A recipient can paste wording from any new guidance item and get source-linked passages from the ESG Report, Supplement and Annual Report using keyword search. This works without an API key or OpenRouter credits; it does not assign a gap or applicability finding.

The Live baseline nine-topic screen searches the ESG Report and Supplement and adds Annual Report passages linked by the Supplement's TCFD index for governance, strategy and risk-management topics. Sample mode can replay the dated November 29 live screen offline or show the earlier prepared two-document example. Neither display makes an AI call. The earlier sample was updated after the supplement revealed Scope 3 emissions and quantified targets; the report-only "Gap" labels on those two topics were false gaps. These are research demonstrations. RioCan specialists would need to verify findings, final standard text and applicability before operational use.

For a class demo without a specialist reviewer, leave the reviewer status at **Not reviewed**. The dashboard performs a local, no-cost check that every cited RioCan PDF page or workbook cell exists and contains content. It labels the baseline results as topic evidence or possible gaps, not verified standard coverage. The source-location check cannot establish that an AI explanation is correct or that guidance applies to RioCan. `testing/ESG_FAST_REVIEW.md` records a separate AI-assisted first pass for future specialist review.

For an internal RioCan pilot, see [PRODUCTION_READINESS.md](PRODUCTION_READINESS.md). It lists the RioCan decisions, approved evidence and reference cases needed before operational use, alongside the engineering work still required.

## How revisions are detected (`revisions.py`)
- New articles are found by comparing links with what was seen before. **Revisions** are found differently: each watched official page is saved, and the next run compares it **line by line** with the saved copy.
- If lines were added or removed, a **📝 REVISED** item appears on the dashboard showing the added (➕) and removed (➖) lines, and the AI explains whether the change matters to RioCan (same 0–3 score).
- The first run only saves the pages (baseline). Pages to watch are listed in `sources.json` (`"kind": "page_watch"`).
- Sample mode shows one **simulated** revision (clearly labelled) so the feature can be demonstrated; it is not a real change.

## How the AI finds evidence: hybrid retrieval (keywords + embeddings)
- RioCan's six documents are split into searchable passages with PDF page or workbook cell locations (plus one passage per property and per tenant). Embeddings (`openai/text-embedding-3-small` via OpenRouter) are cached in `data/report_index.json` and included in the presentation ZIP. If source documents change, rebuild the index explicitly before presenting. A normal dashboard run will use keyword search if the index is stale, rather than silently re-embed every passage.
- For each update we rank passages two ways: **BM25 keyword search** (exact terms such as "CSDS 2", "Scope 3") and **embedding cosine similarity** (same meaning in different words, e.g. "carbon emissions" ~ "GHG").
- The two rankings are merged with **Reciprocal Rank Fusion**; only the top passages are given to the AI as evidence (`riocan_docs.py`). Without a key it falls back to keywords only.
- Embeddings also group **duplicate news**: a headline from a different outlet with cosine similarity ≥ 0.80 to an analysed story is filed under it instead of being analysed again (`pipeline.py`).
- `compare_retrieval.bat` shows keyword vs embedding vs hybrid results side by side (`data/retrieval_comparison.txt`).

## How relevance is judged (RioCan's definition, 0–3)
A record is **relevant** if it is about RioCan, one of its properties or tenants, or could change RioCan's rent, occupancy, costs or rights (MGOC50 Technical Implementation, 2.1).
**3** highly relevant (act on it) · **2** relevant (a clear effect) · **1** mildly relevant (background) · **0** not relevant. Scores 2–3 are **alerts**.

**Agentic workflow for every new news item** (`workflow.py`):
1. **Extract** (AI call 1): the record's event, type, companies, places and numbers in a fixed JSON format.
2. **Look up** (code): RioCan properties, top tenants, competing landlords and RioCan cities the record names; **RAG**: hybrid keyword + embedding search for passages in RioCan's documents.
3. **Gate**: if code already found a direct link (RioCan, one of its properties, or a top-30 tenant) the record goes straight to scoring; otherwise AI call 2 asks "Is this relevant to RioCan? yes/no" with RioCan's checklist (six ways in, three reasons out). A *no* stops here with score 0.
4. **Score** (AI call 3): RioCan's definition, the six ways, the 0–3 scale, 5 worked examples, the facts and the passages; the 4-part explanation (what happened, what it touches, effect on rent/occupancy/costs/risk, good/bad/unclear) is written **before** the score.
5. **Check** (code): score range; place rule (tenant news about one store in a city with no RioCan property is *no link*); every number and property name in the explanation must appear in the record or the facts, otherwise it is flagged on the dashboard.
Duplicates (same story, different outlet) are removed before step 1 with headline embeddings.

**Building permits** are scored by code on the same 0–3 scale (`municipal.py`, `PERMIT_RULES`): big projects or major work close to a property score highest; routine work (interior repairs, HVAC, plumbing, signs, locks) scores 0 and is not saved. Toronto distances are estimated from street numbers, calibrated on RioCan's own properties.

`reanalyse.bat` re-runs the workflow on saved news after the method changes (about 3 AI calls per item).
**Reliability of each run:** OpenRouter calls retry after a 429 (too many requests) with longer waits and stop on 402/403 (credit or key limit used up); a record that could not be judged is retried next run, never shown as not relevant. The sidebar's *Sources monitored* list shows each source's result from the last check (✅ new items, ⚪ nothing new, ❌ failed), so a broken source never looks like a quiet day.

Every item shows **Primary/Secondary**, a **reliability** level (High = official/company release, Medium = established media, Low = other) and whether it is **confirmed**.

## Testing (`evaluate.py`, `testing/`)
**Test set:** 147 real records labelled 0–3 with RioCan's definition (`testing/test_set.jsonl`, rules in `testing/LABELLING_RULES.md`): 86 news items (tenants, ESG standards, competitors, municipal news), 20 Toronto development applications / zoning by-law amendments, 12 building permits, 14 council agenda items and 15 by-laws (Ottawa, Calgary and Mississauga eSCRIBE agendas). Labels: 100 × 0, 33 × 1, 13 × 2, 1 × 3.

**Methods compared** (same model, DeepSeek V4.1 Flash via OpenRouter, same records):

| Method | Records | Exact | Within 1 | Mean error | Alert precision | Alert recall | Alert F1 |
|---|---|---|---|---|---|---|---|
| A — just ask the LLM (one call, no definition) | 147 | 40% | 90% | 0.71 | 30% | 64% | 0.41 |
| B — one informed call (definition + facts + RAG) | 147 | **71%** | 100% | **0.29** | **88%** | 50% | 0.64 |
| C — workflow v1, hybrid search, k=4 | 118 | 59% | 98% | 0.44 | 62% | 36% | 0.46 |
| C — workflow v1, keyword search, k=4 | 118 | 65% | 99% | 0.36 | 86% | 43% | 0.57 |
| C — workflow v1, hybrid search, k=8 | 118 | 62% | 99% | 0.40 | 86% | 43% | 0.57 |
| **C2 — workflow v2, hybrid search, k=4** | 147 | 68% | 99% | 0.33 | 67% | **71%** | 0.69 |
| C2 — workflow v2, keyword search, k=4 | 147 | 65% | 99% | 0.35 | 67% | 57% | 0.61 |
| **System as built** (C2 + code rules for permits + code filter before agenda items) | 147 | 69% | 99% | 0.32 | 65% | **79%** | **0.71** |

Alert = score 2 or 3. Full results: `testing/report.md`, `testing/summary.json`, and the dashboard's Validation workspace. Workflow v1 no longer exists, so its results are for the first 118 records only.

**What we learned**
- **Our approach beats "just ask the LLM"** (F1 0.71 vs 0.41, mean error 0.32 vs 0.71). Asking the LLM alone over-alerts (70% of its alerts were not relevant) and calls routine council items "mildly relevant" (13 of 21 routine agenda items and by-laws scored 1 instead of 0).
- **v1 → v2.** Error analysis of v1 showed (a) RioCan sites named by address (e.g. "3180 Dufferin St") were not recognised, so the gate rejected a rezoning at a RioCan property, and (b) tenant results were under-scored. v2 matches addresses from RioCan's AIF property schedule, lets code pass records with a direct link straight to scoring, and adds two worked examples taken from RioCan's own definition. Alert recall rose from 36% to 71%.
- **B vs C2: a trade-off.** The one-call method is more often exactly right (71% vs 68%) and its alerts are more precise (88% vs 67%), but it misses half of the alerts (recall 50% vs 71%) and missed both relevant planning items near RioCan centres among the new agenda records (Sage Hill, St. Laurent Blvd). For a monitoring tool a missed alert costs more than an extra one to review, so the dashboard uses C2.
- **Where C2 over-alerts:** city-wide cost items still at report stage (Ottawa development-charge negotiations, Calgary off-site levies, Calgary rezoning-exemption repeal) were scored 2; our labels say 1 until a final change sets new costs. These are judgement calls a RioCan analyst could reasonably score either way.
- **Search method and k.** Keyword-only was ahead in v1, hybrid in v2; with 147 records one record is ~0.7%, so these differences are within noise. Hybrid is kept because it also finds passages that use different words.

**Innovative features, with test results**
- **Code rules for building permits** instead of the LLM (12 permits): exact 50% vs 42%, mean error 0.50 vs 0.58, at no AI cost — permits are most of the volume (thousands per run).
- **Code filter before the model for council agendas and by-laws** (29 records): only 8 sent to the model (72% of calls saved), keeping all 8 labelled-relevant records and dropping no alerts. On a real run it sent 13 of 400 agenda items to the model.
- **Code-first gate, property and tenant look-ups, and code checks on every explanation** (v1 → v2 above): alert recall 36% → 71%.
- **Duplicate detection with embeddings** and **official-release preference**: the same story from several outlets is analysed once and shown with the company's or regulator's own link.

**Limitations (honest caveats)**
- v2, and the agenda filter's word list, were adjusted after looking at errors on this same set, so their scores may be optimistic. To limit this, the new worked examples come from RioCan's definition, not from test records.
- Only 14 records are alerts (label 2–3), so alert precision/recall can move a lot with a few records; none of the new agenda records is an alert (the agendas pulled had no major item at a RioCan site).
- The 29 agenda records were scored after property and tenant passages were added to the RAG index; the first 118 were scored before.
- Labels were drafted with Claude (allowed by the brief) using RioCan's written definition and checked for consistency with the labelling rules; they were not made by RioCan staff.

Re-run: double-click `evaluate.bat` (results are cached per record; only new methods or records call the AI).

## Setup (Windows)
1. Install Python from https://www.python.org/downloads/ (tick **"Add Python to PATH"**).
2. Copy `.env.example` to `.env` and paste the team OpenRouter key (from "Course Project Resources.html" → Copy API key):
   `OPENROUTER_API_KEY=sk-or-v1-...`  — never share or submit `.env`.
3. Only if `data/docs` or `data/report_index.json` is missing: double-click **`build_index.bat`** (downloads RioCan's official PDFs and builds the embedding index, about a cent).
4. Double-click **`run.bat`** → the dashboard opens at http://localhost:8501.

## Setup (Mac / Linux)
1. Install Python 3 from https://www.python.org/downloads/.
2. Create `.env` as in step 2 above (in Terminal: `cp .env.example .env`, then edit it).
3. The ZIP already includes the index. Only if RioCan source documents have changed, run `python3 riocan_docs.py` in this folder to rebuild it; this uses OpenRouter embeddings.
4. `sh run_mac.sh` → the dashboard opens at http://localhost:8501. Daily run: `python3 pipeline.py`, then `python3 digest.py`.

To build a clean presentation archive, run `python3 package_demo.py` with Python 3.11+. The resulting ZIP is saved in the parent folder's `output/` directory and excludes `.env`, virtual environments and local reviewer state. It includes the local database (`data/monitor.db`) and `data/last_run.json`, so a fresh copy opens with the saved results.

No key or no internet? Choose **Sample (offline, pre-computed)** in the sidebar and click **Run checks now**: the dashboard fills with saved real results, and the Validation workspace works too.

## Daily use
| File | What it does |
|---|---|
| `run.bat` | Opens the dashboard. Click **Run checks now** in the sidebar. |
| `selftest.bat` | Checks every source can be reached; writes `data/selftest_log.txt`. |
| `evaluate.bat` | Runs the relevance test set and writes `testing/report.md`. |
| `geocode.bat` | Fills in missing property coordinates (OpenStreetMap) and rebuilds the RAG index with properties and tenants. |
| `run_daily.bat` | Runs all checkers + writes today's digest (`data/digests/`). |
| `schedule_daily.bat` | Creates a Windows scheduled task that runs `run_daily.bat` every day at 7:45 AM. |

Optional email digest: add `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` and `DIGEST_TO` (approved recipients, comma-separated) to `.env`.

## Cost control
At most 8 new news items per source are analysed per run (`config.py`). A first full run is roughly 100 AI calls (a few cents with DeepSeek V4.1 Flash); later daily runs only analyse new items.
The ESG comparison is cached for unchanged official text and the same RioCan documents. Reusing a query within a run reuses its embedding. Sample mode and the review worksheet use no OpenRouter calls. Rebuilding the full document embedding index is a separate, explicit step.

## Code map
`sources.json` sources · `embeddings.py` embeddings · `fetcher.py` news collection · `municipal.py` permits · `regions.py` regions & properties · `tenant_watch.py` tenant matching · `analyzer.py` AI prompts · `relevance.py` scoring rubric · `pipeline.py` runs everything · `storage.py` memory (SQLite) · `digest.py` daily digest · `gap_checker.py` CSDS 2 check · `app.py` dashboard
