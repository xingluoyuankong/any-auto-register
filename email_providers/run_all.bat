@echo off
chcp 65001 >nul 2>&1
title 邮箱提供商自动注册系统

echo ========================================================
echo           邮箱提供商自动注册系统
echo ========================================================
echo.

cd /d "%~dp0\.."

REM 检查 Python 环境
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Python，请先安装 Python 3.11+
    pause
    exit /b 1
)

REM 检查 Playwright
python -c "import playwright" >nul 2>&1
if %errorlevel% neq 0 (
    echo [INFO] 安装 Playwright...
    pip install playwright
    python -m playwright install chromium
)

echo.
echo 运行模式:
echo   1. 全部运行 (all)
echo   2. 简单组 (tutanota, mailcom, gmx, aol)
echo   3. 中等组 (163, 126, yeah, zoho)
echo   4. 困难组 (proton, yandex, mailru, sina, sohu, qq, naver, kakao, icloud)
echo   5. 单个提供商
echo.

set /p choice="请选择 (1-5, 默认1): "

if "%choice%"=="2" (
    set PHASE=simple
) else if "%choice%"=="3" (
    set PHASE=medium
) else if "%choice%"=="4" (
    set PHASE=hard
) else if "%choice%"=="5" (
    set /p provider="输入提供商名称: "
    set PROVIDER_ARG=--provider %provider%
) else (
    set PHASE=all
)

echo.
echo 开始运行...
echo.

if defined PROVIDER_ARG (
    python email_providers/run_all.py %PROVIDER_ARG% --headless --retries 3
) else (
    python email_providers/run_all.py --phase %PHASE% --headless --retries 3
)

echo.
echo ========================================================
echo 运行完成！
echo 结果保存在: email_providers/results/
echo ========================================================
pause
