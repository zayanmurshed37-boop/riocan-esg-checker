# ESG checker operator guide

This is a **standalone public-data research screen**. It compares official environmental guidance with RioCan's bundled public 2026 ESG Report and 2026 ESG Supplement (2025 data). It does not decide whether RioCan has complied with a law or standard. It does not need RioCan private data or access to its systems.

## Start

1. Unzip the release and open the `riocan_monitor` folder.
2. Install Python 3.11 or newer. On Windows, tick **Add Python to PATH**.
3. Windows: double-click `run.bat`. Mac/Linux: run `sh run_mac.sh` in a terminal. The launcher creates a local `.venv`, installs the pinned packages, then opens `http://localhost:8501`.
4. Select the **ESG review** workspace. Sample mode is the default and needs no key or OpenRouter credits.

## Workspace navigation

Use the sidebar to open **ESG review**, **Updates**, **Municipal activity**, **Portfolio**, **Digest**, or **Validation**. ESG review separates **Guidance comparison**, **Climate baseline**, and **Disclosure search**. Comparison results place source evidence beside the suggested follow-up and review record. Expand **Source verification & analysis details** for captured text, model information and document hashes.

## Use without an API key

- Open either prepared guidance comparison or the dated saved baseline. Each is clearly labelled as a replay, not a fresh check.
- Paste a new guidance sentence into **Search RioCan's public disclosures**. This keyword search returns source passages without AI judgment or API cost. Open the linked PDF page or workbook to inspect the context.

## Run a fresh AI comparison

1. Copy `.env.example` to `.env` inside `riocan_monitor`. Add your own `OPENROUTER_API_KEY` there. Never put `.env` in GitHub, a ZIP, or a screenshot.
2. Restart the dashboard and select **Live** in the sidebar.
3. In **ESG review → Guidance comparison**, choose a monitored official update or **Enter an official guidance URL**. The direct URL option accepts CSSB/FRASCanada, IFRS/ISSB, OSC, or GRESB pages and PDFs. Enter a descriptive title and the publication date if known. For a PDF with several updates, enter the exact section heading in the focus field.
4. Click **Compare** once. A substantive fresh item normally uses two OpenRouter chat calls and one embedding call. Unchanged source text, model and prompt settings are cached locally. A routine item normally uses one chat call. Do not rerun the full news monitor or nine-topic baseline merely to check one URL.
5. Read the **official source**, the captured excerpt, the cited RioCan passages, and the date/model fields before using the suggestion. The document hash expander identifies the bundled RioCan files used. “Review needed” is a question to investigate; “Insufficient evidence” means the supplied public material cannot establish applicability or a conclusion; “Outside current screen” means the item is outside this environmental comparison.

## Maintain the local copy

- Local results and review notes live under `data/`. Back up that folder if you want to keep your run history. The release ZIP intentionally excludes the local database, credentials, and run history.
- The bundled RioCan documents are dated. After RioCan publishes a newer ESG Report or Supplement, update the document URLs in `config.py` and run `python riocan_docs.py` to rebuild the search index. Rebuilding embeddings uses OpenRouter credits; do it only for new source documents.
- If an official page is unavailable, the comparison stops with an error rather than presenting a fresh finding. Try the source link directly, or use the no-key passage search with text you can read from the official document.
- The dashboard has no login and is intended for one person's local computer. Do not expose this localhost app directly as a public web service with a personal API key.

## What has been checked

The release includes a 20-case development set, a five-case untouched holdout, automated source-location checks, and a second AI review on supplied excerpts. See `testing/ESG_ACCEPTANCE_REPORT.md`. These checks show where the tool works and fails; they are not an expert-reviewed compliance accuracy score. The news relevance test is separate and must not be described as ESG-checker accuracy.
