@echo off
setlocal EnableExtensions
chcp 936 >nul
cd /d "%~dp0"

rem ===== 所有本地服务统一由本文件启动 =====
if not defined ZX_MUSIC_ROOT set "ZX_MUSIC_ROOT=D:\CZH\.zhixian-music-eval\ace-music"
if not defined ZX_MUSIC_EXE set "ZX_MUSIC_EXE=%ZX_MUSIC_ROOT%\bin\acemusic.exe"
if not defined ZX_MUSIC_MODELS set "ZX_MUSIC_MODELS=%ZX_MUSIC_ROOT%\models"
if not defined ZX_MUSIC_PORT if exist "%~dp0backend\.env" (
  for /f "tokens=1,2 delims==" %%a in ('findstr /b /c:"MUSIC_VOCAL_PORT=" "%~dp0backend\.env"') do set "ZX_MUSIC_PORT=%%b"
)
if not defined ZX_MUSIC_PORT set "ZX_MUSIC_PORT=23765"
if not defined ZX_DEV_API_PORT if exist "%~dp0frontend\.env" (
  for /f "tokens=1,2 delims==" %%a in ('findstr /b /c:"ZX_DEV_API_PORT=" "%~dp0frontend\.env"') do set "ZX_DEV_API_PORT=%%b"
)
if not defined ZX_DEV_API_PORT set "ZX_DEV_API_PORT=5000"
set "ZX_MUSIC_PORT" | findstr /x /r "ZX_MUSIC_PORT=[0-9][0-9]*" >nul
if errorlevel 1 (
  echo   [错误] ZX_MUSIC_PORT 必须是数字端口。
  exit /b 1
)
set "ZX_DEV_API_PORT" | findstr /x /r "ZX_DEV_API_PORT=[0-9][0-9]*" >nul
if errorlevel 1 (
  echo   [错误] ZX_DEV_API_PORT 必须是数字端口。
  exit /b 1
)

rem ===== 服务窗口入口，由本文件统一分发 =====
if /i "%~1"=="--backend" goto BACKEND
if /i "%~1"=="--frontend" goto FRONTEND
if /i "%~1"=="--vocal" goto VOCAL

rem ===== 主入口：启动模型服务、API、Worker 和前端 =====
title 知弦 AI 一键启动
echo.
echo   ============================================
echo     知弦 AI 音乐创作平台  一键启动
echo   ============================================
echo     后端 API    http://127.0.0.1:%ZX_DEV_API_PORT%
echo     前端页面    http://127.0.0.1:5180
echo     AI 音乐     http://127.0.0.1:%ZX_MUSIC_PORT%
echo   ============================================
echo.

set "SKIP_BE="
set "SKIP_FE="
set "SKIP_MUSIC="
netstat -ano -p tcp | findstr /i /r /c:":%ZX_DEV_API_PORT% .*LISTENING" >nul 2>&1
if not errorlevel 1 set "SKIP_BE=1"
netstat -ano -p tcp | findstr /i /r /c:":5180 .*LISTENING" >nul 2>&1
if not errorlevel 1 set "SKIP_FE=1"
netstat -ano -p tcp | findstr /i /r /c:":%ZX_MUSIC_PORT% .*LISTENING" >nul 2>&1
if not errorlevel 1 set "SKIP_MUSIC=1"

if not defined SKIP_BE goto START_SERVICES
powershell.exe -NoProfile -Command "try { $r = Invoke-RestMethod 'http://127.0.0.1:%ZX_DEV_API_PORT%/api/health' -TimeoutSec 4; if ($r.status -eq 'ok' -and $r.env -eq 'development') { $api = Invoke-RestMethod 'http://127.0.0.1:%ZX_DEV_API_PORT%/api/openapi.json' -TimeoutSec 4; if ($api.paths.PSObject.Properties.Name -contains '/api/v1/creation-tasks') { exit 0 } } } catch {}; exit 1"
if errorlevel 1 (
  echo   [错误] %ZX_DEV_API_PORT% 已被其他程序占用，无法确认知弦 API。
  pause
  exit /b 1
)

:START_SERVICES
if defined SKIP_MUSIC (
  powershell.exe -NoProfile -Command "try { $r = Invoke-RestMethod 'http://127.0.0.1:%ZX_MUSIC_PORT%/api/identity' -TimeoutSec 4; if ($r.service -eq 'acemusic') { exit 0 } } catch {}; exit 1"
  if errorlevel 1 (
    echo   [错误] %ZX_MUSIC_PORT% 已被占用，端口上没有 ACE Music 服务。
    pause
    exit /b 1
  )
  echo   [提示] ACE Music 已在 %ZX_MUSIC_PORT% 运行，等待模型就绪。
) else (
  if not exist "%ZX_MUSIC_EXE%" (
    echo   [错误] 找不到 ACE Music CLI：%ZX_MUSIC_EXE%
    pause
    exit /b 1
  )
  if not exist "%ZX_MUSIC_MODELS%" (
    echo   [错误] 找不到 ACE Music 模型目录：%ZX_MUSIC_MODELS%
    echo   [提示] 请先下载 ACE Music V1 Flash 模型。
    pause
    exit /b 1
  )
  start "知弦 AI ACE Music %ZX_MUSIC_PORT%" cmd /k call "%~f0" --vocal
  echo   [ACE Music] 正在启动 V1 Flash，使用 MXFP8 和 vLLM。
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\start-worker.ps1"

if defined SKIP_BE (echo   [提示] %ZX_DEV_API_PORT% 端口上的 API 已运行。) else start "知弦 后端 API %ZX_DEV_API_PORT%" cmd /k call "%~f0" --backend
if defined SKIP_FE (echo   [提示] 5180 端口上的前端已运行。) else start "知弦 前端 Vite 5180" cmd /k call "%~f0" --frontend

call :WAIT_MUSIC
if errorlevel 1 echo   [警告] ACE Music 未在等待时间内就绪，AI 演唱暂不可用。

echo.
echo   服务启动流程已完成。关闭对应服务窗口即可停止服务。
echo   本窗口将在 5 秒后自动关闭。
ping -n 6 127.0.0.1 >nul 2>&1
exit /b 0

:VOCAL
title 知弦 AI ACE Music %ZX_MUSIC_PORT%
if not exist "%ZX_MUSIC_EXE%" (
  echo.
  echo   [错误] 找不到 ACE Music CLI。
  echo   [错误] 路径：%ZX_MUSIC_EXE%
  pause
  exit /b 1
)
set "ACEMUSIC_HOST=http://127.0.0.1:%ZX_MUSIC_PORT%"
echo.
echo   [ACE Music] 地址：http://127.0.0.1:%ZX_MUSIC_PORT%
echo   [ACE Music] 模型：ACE Music V1 Flash，MXFP8，vLLM
echo   [ACE Music] 正在加载模型，请保持此窗口打开。
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0backend\start-acemusic.ps1" -CliPath "%ZX_MUSIC_EXE%" -Port "%ZX_MUSIC_PORT%" -Models "%ZX_MUSIC_MODELS%"
set "MUSIC_EXIT=%errorlevel%"
echo.
if not "%MUSIC_EXIT%"=="0" echo   [ACE Music] 启动失败，退出码：%MUSIC_EXIT%
if "%MUSIC_EXIT%"=="0" echo   [ACE Music] 服务已就绪，关闭窗口会自动停止后台模型服务。
pause
exit /b %MUSIC_EXIT%

:BACKEND
title 知弦 后端 API %ZX_DEV_API_PORT%
cd /d "%~dp0backend"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=D:\kft\miniconda\envs\ai-media\python.exe"
if not exist "%PY%" set "PY=python"
echo.
echo   [后端] 目录   ：%CD%
echo   [后端] Python ：%PY%
echo   [后端] 地址   ：http://127.0.0.1:%ZX_DEV_API_PORT%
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
    echo   [前端] 依赖安装失败，请检查 Node.js 环境后重试。
    pause >nul
    exit /b 1
  )
)
echo.
echo   [前端] 地址：http://127.0.0.1:5180
echo.
call npm run dev
echo.
echo   [前端] 服务已停止，退出码 %errorlevel%。按任意键关闭窗口。
pause >nul
exit /b

:WAIT_MUSIC
powershell.exe -NoProfile -Command "$deadline = (Get-Date).AddMinutes(25); do { try { $id = Invoke-RestMethod 'http://127.0.0.1:%ZX_MUSIC_PORT%/api/identity' -TimeoutSec 5; if ($id.service -eq 'acemusic') { $info = Invoke-RestMethod 'http://127.0.0.1:%ZX_MUSIC_PORT%/api/info' -TimeoutSec 5; if ($info.readiness -eq 'ready') { exit 0 } } } catch {}; Start-Sleep -Seconds 5 } while ((Get-Date) -lt $deadline); exit 1"
if errorlevel 1 exit /b 1
echo   [ACE Music] V1 Flash、MXFP8 和 vLLM 均已就绪。
exit /b 0