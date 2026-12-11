@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"

set "PYW=C:\Users\User\AppData\Local\Programs\Python\Python312\pythonw.exe"
set "PY=C:\Users\User\AppData\Local\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"

if "%~1"=="--silent" (
    if exist "%PYW%" (
        start "" "%PYW%" -m scrapers.daily_refresh --full --no-open --headless
        exit /b 0
    )
)

echo [Japan Family Deals] Running 4x-daily full multi-source refresh (Flights 1+2, 7 Hotel Sources, Unique Photos, Firebase Deploy)...
"%PY%" -m scrapers.daily_refresh --full --no-open
start "" "https://japan-family-deals-hk.web.app"
timeout /t 3 >nul
