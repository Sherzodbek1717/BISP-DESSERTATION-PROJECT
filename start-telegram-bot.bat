@echo off
rem Sean AI: run the Telegram bot for drivers. Start the website (start.bat) as well.
setlocal
cd /d "%~dp0"
title Sean AI Telegram bot - keep this window open
if not exist ".venv\Scripts\python.exe" (
    echo  Sean AI is not set up yet. Double-click setup.bat first.
    pause
    exit /b 1
)
echo.
echo  Create a bot with @BotFather in Telegram to get a token and a username.
echo  The token stays on this computer only. Never post it online.
echo.
if not defined TELEGRAM_BOT_TOKEN set /p "TELEGRAM_BOT_TOKEN=Paste the bot token and press Enter: "
if not defined TELEGRAM_BOT_USERNAME set /p "TELEGRAM_BOT_USERNAME=Bot username (without @): "
".venv\Scripts\python.exe" manage.py run_telegram_bot
pause
