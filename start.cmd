@echo off
setlocal
chcp 936 >nul
cd /d "%~dp0"
if not defined ZX_DEV_API_PORT if exist "%~dp0frontend\.env" (
  for /f "tokens=1,2 delims==" %%a in ('findstr /b /c:"ZX_DEV_API_PORT=" "%~dp0frontend\.env"') do set "ZX_DEV_API_PORT=%%b"
)
if not defined ZX_DEV_API_PORT set "ZX_DEV_API_PORT=5000"
set ZX_DEV_API_PORT | findstr /x /r "ZX_DEV_API_PORT=[0-9][0-9]*" >nul
if errorlevel 1 (
  echo   [后端] ZX_DEV_API_PORT 必须为数字端口。
  exit /b 1
)

rem ===== 子流程入口：由主流程通过 start 拉起 =====
if /i "%~1"=="--backend" goto BACKEND
if /i "%~1"=="--frontend" goto FRONTEND

rem ===== 主流程：一键拉起前后端两个窗口 =====
title 知弦 AI 一键启动
echo.
echo   ============================================
echo     知弦 AI 音乐创作平台  一键启动
echo   ============================================
echo     后端 API    http://127.0.0.1:%ZX_DEV_API_PORT%
echo     前端页面    http://127.0.0.1:5180
echo   ============================================
echo.

set "SKIP_BE="
set "SKIP_FE="
netstat -ano -p tcp | findstr /i /r /c:":%ZX_DEV_API_PORT% .*LISTENING" >nul 2>&1
if not errorlevel 1 set "SKIP_BE=1"
netstat -ano -p tcp | findstr /i /r /c:":5180 .*LISTENING" >nul 2>&1
if not errorlevel 1 set "SKIP_FE=1"

if not defined SKIP_BE goto START_WORKER
powershell.exe -NoProfile -Command "try { $r = Invoke-RestMethod 'http://127.0.0.1:%ZX_DEV_API_PORT%/api/health' -TimeoutSec 4; if ($r.status -eq 'ok' -and $r.env -eq 'development') { $api = Invoke-RestMethod 'http://127.0.0.1:%ZX_DEV_API_PORT%/api/openapi.json' -TimeoutSec 4; if ($api.paths.PSObject.Properties.Name -contains '/api/v1/creation-tasks') { exit 0 } } } catch {}; exit 1"
if not errorlevel 1 goto START_WORKER
echo   [后端] %ZX_DEV_API_PORT% 已被其他服务或非开发实例占用，请释放该端口后重新启动。
pause
exit /b 1

:START_WORKER
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\start-worker.ps1"

if defined SKIP_BE (echo   [提示] %ZX_DEV_API_PORT% 端口已有服务在运行，跳过后端启动。) else start "知弦 后端 API %ZX_DEV_API_PORT%" cmd /k call "%~f0" --backend
if defined SKIP_FE (echo   [提示] 5180 端口已有服务在运行，跳过前端启动。) else start "知弦 前端 Vite 5180" cmd /k call "%~f0" --frontend

echo.
echo   执行完毕；关闭对应的服务窗口即可停止服务。
echo   本启动器窗口 5 秒后自动关闭。
ping -n 6 127.0.0.1 >nul 2>&1
exit /b 0

:BACKEND
title 知弦 后端 API %ZX_DEV_API_PORT%
cd /d "%~dp0backend"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=D:\kft\miniconda\envs\ai-media\python.exe"
if not exist "%PY%" set "PY=python"
echo.
echo   [后端] 目录   : %CD%
echo   [后端] Python : %PY%
echo   [后端] 地址   : http://127.0.0.1:%ZX_DEV_API_PORT%
echo.
"%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %ZX_DEV_API_PORT%
echo.
echo   [后端] 服务已停止，退出码 %errorlevel%。按任意键关闭窗口。
pause >nul
exit /b

:FRONTEND
title 知弦 前端 Vite 5180
cd /d "%~dp0frontend"
if not exist "node_modules\vite" (
  echo   [前端] 首次运行，正在安装依赖 npm install ...
  call npm install
  if errorlevel 1 (
    echo   [前端] 依赖安装失败，请检查 Node.js 与网络后重试。
    pause >nul
    exit /b 1
  )
)
echo.
echo   [前端] 地址 : http://127.0.0.1:5180
echo.
call npm run dev
echo.
echo   [前端] 服务已停止，退出码 %errorlevel%。按任意键关闭窗口。
pause >nul
exit /b
