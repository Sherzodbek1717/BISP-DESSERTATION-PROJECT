@echo off
rem Sean AI: run the website and the Telegram bot for drivers together.
rem The website sends new loads to the drivers, so it must start with the same token as the bot.
setlocal
cd /d "%~dp0"
title Sean AI Telegram bot - keep this window open
if not exist ".venv\Scripts\python.exe" (
    echo  Sean AI is not set up yet. Double-click setup.bat first.
    pause
    exit /b 1
)
echo.
echo  This file starts the website and the bot. If the website is already running, close its black window first.
echo.
echo  Create a bot with @BotFather in Telegram to get a token and a username.
echo  The token stays on this computer only. Never post it online.
echo.
if not defined TELEGRAM_BOT_TOKEN set /p "TELEGRAM_BOT_TOKEN=Paste the bot token and press Enter: "
if not defined TELEGRAM_BOT_USERNAME set /p "TELEGRAM_BOT_USERNAME=Bot username (without @): "
start "Sean AI" start.bat
".venv\Scripts\python.exe" manage.py run_telegram_bot
pause
