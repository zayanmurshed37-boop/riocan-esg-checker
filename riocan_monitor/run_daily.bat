@echo off
rem Runs every checker once and writes today's digest. Used by the daily schedule.
cd /d "%~dp0"
rem be polite: at most one request per minute to the same server
set POLITE_SECONDS=60
python pipeline.py >> data\daily_log.txt 2>&1
python digest.py >> data\daily_log.txt 2>&1
