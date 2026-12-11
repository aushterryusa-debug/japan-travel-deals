@echo off
setlocal
cd /d "%~dp0"
python -m analysis.value_ranker
call npx --yes firebase-tools deploy --only hosting:japan-family-deals-hk
start "" "https://japan-family-deals-hk.web.app"
