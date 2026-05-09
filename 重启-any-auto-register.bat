@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

set "ROOT_DIR=%cd%"
set "VENV_PY=%ROOT_DIR%\.venv\Scripts\python.exe"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "ELECTRON_RUN_AS_NODE="
set "NODE_OPTIONS="
set "PORT=8000"
set "SOLVER_PORT=8889"
set "ELECTRON_APP_NAME=any-auto-register"
set "ELECTRON_DIR=%ROOT_DIR%\electron"
set "ELECTRON_BIN="
set "ELECTRON_MODE="

echo [信息] 工作目录: %ROOT_DIR%
echo [信息] 重启前执行旧进程回收、项目缓存清理与依赖自检...
call :stop_existing_runtime
call :clear_project_caches
call :clear_electron_runtime_caches
call :bootstrap_python_deps
echo [信息] 重启桌面端，后端将由 Electron 自动拉起并托管。

call :resolve_electron
if not defined ELECTRON_MODE call :bootstrap_electron
if not defined ELECTRON_MODE (
    echo [错误] Electron 依赖仍未就绪，无法启动桌面端。
    pause
    exit /b 1
)

call :launch_electron
set "EXIT_CODE=%ERRORLEVEL%"
echo.
echo [信息] 桌面端已退出，正在关闭主后端、solver 与残留进程...
call :stop_existing_runtime
echo [结束] 桌面端已退出，代码: %EXIT_CODE%
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%

:stop_existing_runtime
echo [信息] 关闭旧的本项目 Electron / Python / 主后端 / solver 残留进程...
call :kill_processes_by_port %PORT% 主后端
call :kill_processes_by_port %SOLVER_PORT% Solver
call :kill_processes_by_project_hint
call :wait_runtime_release
goto :eof

:kill_processes_by_port
set "TARGET_PORT=%~1"
set "TARGET_NAME=%~2"
if "%TARGET_PORT%"=="" goto :eof
for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%TARGET_PORT% .*LISTENING"') do (
    if not "%%P"=="0" (
        echo [信息] 结束占用 %TARGET_PORT% 端口的%TARGET_NAME%进程 PID=%%P
        taskkill /PID %%P /F >nul 2>nul
    )
)
goto :eof

:kill_processes_by_project_hint
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = [IO.Path]::GetFullPath('%ROOT_DIR%');" ^
  "$needle = '%ELECTRON_APP_NAME%';" ^
  "$names = @('python.exe','pythonw.exe','electron.exe','any-auto-register.exe','backend.exe','node.exe');" ^
  "$targets = Get-CimInstance Win32_Process | Where-Object {" ^
  "  ($names -contains $_.Name) -and (( $_.CommandLine -and ($_.CommandLine -like ('*' + $root + '*') -or $_.CommandLine -like ('*' + $needle + '*'))) -or ($_.ExecutablePath -and ($_.ExecutablePath -like ('*' + $root + '*') -or $_.ExecutablePath -like ('*' + $needle + '*'))))" ^
  "};" ^
  "foreach ($p in $targets) { try { Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop; Write-Host ('[信息] 已结束项目进程 PID=' + $p.ProcessId + ' Name=' + $p.Name) } catch {} }"
goto :eof

:wait_runtime_release
echo [信息] 等待旧进程完全退出并释放主后端/solver端口...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = [IO.Path]::GetFullPath('%ROOT_DIR%');" ^
  "$needle = '%ELECTRON_APP_NAME%';" ^
  "$ports = @(%PORT%, %SOLVER_PORT%);" ^
  "$names = @('python.exe','pythonw.exe','electron.exe','any-auto-register.exe','backend.exe','node.exe');" ^
  "$released = $false;" ^
  "for ($i = 0; $i -lt 20; $i++) {" ^
  "  $procs = Get-CimInstance Win32_Process | Where-Object {" ^
  "    ($names -contains $_.Name) -and (( $_.CommandLine -and ($_.CommandLine -like ('*' + $root + '*') -or $_.CommandLine -like ('*' + $needle + '*'))) -or ($_.ExecutablePath -and ($_.ExecutablePath -like ('*' + $root + '*') -or $_.ExecutablePath -like ('*' + $needle + '*'))))" ^
  "  };" ^
  "  $listeners = foreach ($p in $ports) { Get-NetTCPConnection -State Listen -LocalPort $p -ErrorAction SilentlyContinue };" ^
  "  if ($procs.Count -eq 0 -and -not $listeners) { $released = $true; break }" ^
  "  Start-Sleep -Milliseconds 500;" ^
  "}" ^
  "if (-not $released) { Write-Host '[警告] 旧运行时释放超时，将继续尝试启动。' }"
goto :eof

:clear_project_caches
echo [信息] 清理项目级缓存（__pycache__ / .pyc / .pyo / pytest / Ruff）...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$root = [IO.Path]::GetFullPath('%ROOT_DIR%');" ^
  "$skipRoots = @([IO.Path]::Combine($root, '.venv'), [IO.Path]::Combine($root, '.git'), [IO.Path]::Combine($root, 'electron', 'node_modules'));" ^
  "$items = Get-ChildItem -LiteralPath $root -Recurse -Force -ErrorAction SilentlyContinue | Where-Object {" ^
  "  $full = $_.FullName;" ^
  "  $isSkipped = $false;" ^
  "  foreach ($skip in $skipRoots) { if ($full -like ($skip + '*')) { $isSkipped = $true; break } }" ^
  "  if ($isSkipped) { return $false }" ^
  "  ($_.PSIsContainer -and @('__pycache__','.pytest_cache','.ruff_cache','.mypy_cache') -contains $_.Name) -or (-not $_.PSIsContainer -and @('.pyc','.pyo') -contains $_.Extension)" ^
  "};" ^
  "foreach ($item in $items) { try { Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop; Write-Host ('[信息] 已删除 ' + $item.FullName) } catch {} }"
goto :eof

:clear_electron_runtime_caches
echo [信息] 清理 Electron 运行时缓存（保留用户配置与数据库）...
call :clear_one_electron_cache_root "%APPDATA%\%ELECTRON_APP_NAME%"
call :clear_one_electron_cache_root "%LOCALAPPDATA%\%ELECTRON_APP_NAME%"
goto :eof

:bootstrap_python_deps
if not exist "%VENV_PY%" (
    echo [警告] 未找到虚拟环境 Python，跳过依赖自检。
    goto :eof
)
"%VENV_PY%" -c "import fastapi,uvicorn,bs4" >nul 2>nul
if errorlevel 1 (
    echo [信息] 检测到 Python 依赖缺失，正在安装 requirements.txt...
    call "%VENV_PY%" -m pip install -r "%ROOT_DIR%\requirements.txt"
    if errorlevel 1 (
        echo [错误] Python 依赖安装失败，请检查 .venv 与网络环境。
        exit /b 1
    )
) else (
    echo [信息] Python 依赖检查通过。
)
goto :eof

:clear_one_electron_cache_root
set "CACHE_ROOT=%~1"
if not exist "%CACHE_ROOT%" goto :eof
for %%D in (
    "Cache"
    "Code Cache"
    "GPUCache"
    "DawnCache"
    "Service Worker\CacheStorage"
    "Service Worker\ScriptCache"
    "blob_storage"
    "Session Storage"
    "Shared Dictionary"
) do (
    if exist "%CACHE_ROOT%\%%~D" (
        echo [信息] 删除 "%CACHE_ROOT%\%%~D"
        rmdir /s /q "%CACHE_ROOT%\%%~D" >nul 2>nul
    )
)
goto :eof

:resolve_electron
set "ELECTRON_BIN="
set "ELECTRON_MODE="
if exist "%ELECTRON_DIR%\node_modules\.bin\electron.cmd" (
    set "ELECTRON_BIN=%ELECTRON_DIR%\node_modules\.bin\electron.cmd"
    set "ELECTRON_MODE=bin"
    goto :eof
)
if exist "%ELECTRON_DIR%\node_modules\electron\dist\electron.exe" (
    set "ELECTRON_BIN=%ELECTRON_DIR%\node_modules\electron\dist\electron.exe"
    set "ELECTRON_MODE=exe"
    goto :eof
)
goto :eof

:bootstrap_electron
where npm >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 npm，无法自动安装 Electron 依赖。
    goto :eof
)
echo [信息] 未发现本地 Electron 运行文件，正在自动安装 Electron 依赖...
call npm.cmd --prefix "%ELECTRON_DIR%" install
if errorlevel 1 (
    echo [错误] npm install 失败，请检查 Node.js / npm 环境。
    goto :eof
)
call :resolve_electron
goto :eof

:launch_electron
if /I "%ELECTRON_MODE%"=="bin" (
    echo [信息] 启动命令: "%ELECTRON_BIN%" "%ELECTRON_DIR%"
    call "%ELECTRON_BIN%" "%ELECTRON_DIR%"
    goto :eof
)
if /I "%ELECTRON_MODE%"=="exe" (
    echo [信息] 启动命令: "%ELECTRON_BIN%" "%ELECTRON_DIR%"
    call "%ELECTRON_BIN%" "%ELECTRON_DIR%"
    goto :eof
)
echo [错误] 未解析到可执行的 Electron 启动方式。
exit /b 1
