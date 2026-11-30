# RioCan ESG checker class project

The working prototype is in [`riocan_monitor/`](riocan_monitor/). The four course PDFs are preserved in [`project_requirements/`](project_requirements/). Treat those PDFs as the project specification; the code's own README describes the current implementation. The prototype also includes RioCan's public 2026 ESG Supplement so the checker can search it alongside the ESG Report.

For a ready-to-unzip copy, download the ZIP from the [latest GitHub release](https://github.com/zayanmurshed37-boop/riocan-esg-checker/releases/latest). The repository and release are private; access requires the owner's GitHub account or an invitation.

## Run the prototype

From `riocan_monitor/`, create a Python 3.11+ virtual environment, install `requirements.txt`, and start Streamlit:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m streamlit run app.py
```

On Windows, use `run.bat` as described in the prototype README. Without an OpenRouter key, choose **Sample (offline, pre-computed)** and click **Run checks now**. Live AI analysis needs an `OPENROUTER_API_KEY` in a local `.env` file; do not put that key in a submitted ZIP.

## Course requirements

- `MGOC50 RioCan Project Description.pdf`: overall goal, deliverables, presentation and grading.
- `MGOC50 RioCan Data Sources.pdf`: RioCan documents and monitoring sources.
- `MGOC50 RioCan Minimum Expectations-1.pdf`: required MVP features, including portable demo, source updates, RAG, OpenRouter, dashboard and 100+ labelled records.
- `MGOC50 RioCan Technical Implementation-1.pdf`: implementation guidance for collection, change detection, relevance and testing. It describes approaches to consider, not a requirement to use its example code verbatim.

The prototype was extracted from `riocan_monitor.zip`. On November 29, 2026, the ESG checker passed 19 focused tests, including an offline Sample update regression, and opened from a clean ZIP without a key or local database. Earlier checks completed a 25-case official-source screen and exercised Live fetching and OpenRouter; see the [acceptance report](riocan_monitor/testing/ESG_ACCEPTANCE_REPORT.md) for results and limits.
