@echo off
rem Runs the relevance methods on the labelled test set (testing\test_set.jsonl). Results: testing\report.md
cd /d "%~dp0"
python evaluate.py
pause
