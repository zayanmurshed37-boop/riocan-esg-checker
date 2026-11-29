@echo off
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
    echo Python was not found. Install it from https://www.python.org/downloads/
    echo IMPORTANT: tick "Add Python to PATH" during installation.
    pause
    exit /b
)
echo Installing required packages (first time only takes 1-2 minutes)...
python -m pip install -q -r requirements.txt
echo Starting the dashboard...
start "" /b cmd /c "timeout /t 6 >nul & start http://localhost:8501"
python -m streamlit run app.py --server.headless true --server.address 127.0.0.1
pause
