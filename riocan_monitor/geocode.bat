@echo off
rem Fills in missing property coordinates (OpenStreetMap), then rebuilds the RAG index with properties and tenants.
cd /d "%~dp0"
python geocode_missing.py
python riocan_docs.py
pause
