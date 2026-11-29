@echo off
rem Creates a Windows scheduled task that runs run_daily.bat every day at 7:45 AM.
rem The computer must be on at that time. Remove it later with:  schtasks /delete /tn "RioCan Monitor" /f
cd /d "%~dp0"
schtasks /create /tn "RioCan Monitor" /tr "\"%~dp0run_daily.bat\"" /sc daily /st 07:45 /f
echo.
echo Done. The monitor will run every day at 7:45 AM.
pause
