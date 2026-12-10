@echo off
rem Sean AI: replace the demo load board with fresh loads dated from today.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo  Sean AI is not set up yet. Double-click setup.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" manage.py seed_marketplace
echo.
pause
