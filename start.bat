@echo off
rem Sean AI: start the website. Double-click this file.
setlocal
cd /d "%~dp0"
title Sean AI - keep this window open
if not exist ".venv\Scripts\python.exe" (
    echo  Sean AI is not set up yet. Double-click setup.bat first.
    pause
    exit /b 1
)
echo.
echo  Starting Sean AI at http://127.0.0.1:8000
echo  Keep this window open while you use the website. Close it to stop.
echo  Logins: dispatcher / broker / manager / admin, password demo12345
echo.
rem Open the browser a few seconds after the server starts.
start "" /b cmd /c "ping -n 5 127.0.0.1 >nul & start "" http://127.0.0.1:8000"
".venv\Scripts\python.exe" manage.py runserver
pause
