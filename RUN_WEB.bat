@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Starting Bike Buyer Predictor (Swiss Editorial Web UI) at http://127.0.0.1:8000 ...
start "" "http://127.0.0.1:8000"
python -X utf8 web_app.py
pause
