@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

if "%~1"=="--silent" (
    python -m scrapers.daily_refresh --full --no-open --headless
) else (
    python -m scrapers.daily_refresh --full
)
exit /b %errorlevel%
