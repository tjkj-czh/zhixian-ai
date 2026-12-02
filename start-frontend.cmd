@echo off
cd /d "%~dp0frontend"
if not exist "node_modules\vite" (
  echo [1/2] Installing frontend dependencies...
  call npm install
)
echo [2/2] Starting frontend at http://127.0.0.1:5180 ...
call npm run dev
pause
