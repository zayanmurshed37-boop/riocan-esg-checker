@echo off
rem Starts the dashboard and saves everything it prints to data\app_log.txt (for troubleshooting)
cd /d "%~dp0"
python --version > data\app_log.txt 2>&1
python -m pip install -q -r requirements.txt >> data\app_log.txt 2>&1
python -c "import streamlit; print('streamlit', streamlit.__version__)" >> data\app_log.txt 2>&1
start "" /b cmd /c "timeout /t 8 >nul & start http://localhost:8501"
python -m streamlit run app.py --server.headless true >> data\app_log.txt 2>&1
