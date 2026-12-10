@echo off
rem Sean AI: one-time setup on Windows. Double-click this file.
setlocal
cd /d "%~dp0"
title Sean AI setup
echo.
echo  Setting up Sean AI. This takes 1-3 minutes the first time.
echo.

rem Find a real Python 3.10+ (the Microsoft Store shortcut "python" fails this test).
set "PY="
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
if not defined PY (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=py -3"
)
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" (
    echo  Creating the virtual environment...
    %PY% -m venv .venv
    if errorlevel 1 goto failed
)

echo  Installing packages...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 goto failed

set "FIRST=0"
if not exist "db.sqlite3" set "FIRST=1"
echo  Preparing the database...
".venv\Scripts\python.exe" manage.py migrate -v 0
if errorlevel 1 goto failed

if "%FIRST%"=="1" (
    echo  Adding demo data...
    ".venv\Scripts\python.exe" manage.py seed_demo --reset
    if errorlevel 1 goto failed
) else (
    echo  Your existing data was kept. Run refresh-loads.bat for fresh demo loads.
)

echo.
echo  Done! Now double-click start.bat to open the website.
echo  Logins: dispatcher / broker / manager / admin, password demo12345
echo.
pause
exit /b 0

:nopython
echo.
echo  Python 3.10 or newer was not found.
echo  1. Install it from https://www.python.org/downloads/windows/
echo     and TICK "Add python.exe to PATH" on the first screen.
echo  2. If Windows still opens the Microsoft Store: Settings, Apps, Advanced app settings,
echo     App execution aliases, and turn OFF python.exe and python3.exe.
echo  3. Then run setup.bat again.
echo.
pause
exit /b 1

:failed
echo.
echo  Something went wrong (see the red text above). Take a screenshot of this window.
echo.
pause
exit /b 1
