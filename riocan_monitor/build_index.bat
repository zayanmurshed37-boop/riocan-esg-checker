@echo off
rem Downloads RioCan official PDFs (ESG report, 2025 annual report, AIF, Q3 2026 report and supplemental)
rem into data\docs and embeds them for RAG. Log: data\index_log.txt
cd /d "%~dp0"
python riocan_docs.py > data\index_log.txt 2>&1
type data\index_log.txt
pause
