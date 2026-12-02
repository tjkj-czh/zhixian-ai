@echo off
cd /d "%~dp0backend"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\kft\miniconda\envs\ai-media\python.exe"
if not exist "%PY%" set "PY=python"
echo Starting Zhixian V2 backend at http://127.0.0.1:5000 ...
echo Using Python: %PY%
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 5000
pause
