@echo off
setlocal
cd /d "%~dp0"
python -m scrapers.daily_refresh --fast-hourly %*
exit /b %errorlevel%
