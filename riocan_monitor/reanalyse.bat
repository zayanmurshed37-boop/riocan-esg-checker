@echo off
rem Re-analyses saved news with the current scoring method. Log: data\reanalyse_log.txt
cd /d "%~dp0"
python reanalyse.py
pause
