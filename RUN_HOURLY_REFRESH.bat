@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
python -m scrapers.daily_refresh --fast-hourly --no-open %*
exit /b %errorlevel%
