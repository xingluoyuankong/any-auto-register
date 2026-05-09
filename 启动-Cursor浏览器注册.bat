@echo off
chcp 65001 >nul
title Cursor 可视浏览器注册
cd /d "E:\API获取工具\auto-register-tools\any-auto-register"

echo ============================================
echo    Cursor 可视浏览器注册
echo    基于 platforms/cursor/browser_register.py
echo    使用 any-auto-register 免费邮箱服务
echo ============================================
echo.
echo 支持的邮箱服务:
echo    [1] GPTMail (mail.chatgpt.org.uk) - 推荐
echo    [2] TempMail.lol (api.tempmail.lol) - 完全免费
echo.
echo 浏览器模式:
echo    [V] 可视模式 (显示浏览器窗口，推荐)
echo    [H] 无头模式 (后台运行)
echo.
echo ============================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

:: 默认配置
set MAILBOX=gptmail
set MODE=--visual

:: 选择邮箱服务
echo 请选择邮箱服务:
echo [1] GPTMail (推荐)
echo [2] TempMail.lol
echo [3] 其他
set /p mail_choice="输入数字 (默认1): "
if "%mail_choice%"=="2" set MAILBOX=tempmail_lol

:: 选择浏览器模式
echo.
echo 请选择浏览器模式:
echo [V] 可视模式 (推荐，可以看到浏览器操作)
echo [H] 无头模式 (后台运行)
set /p mode_choice="输入字母 (默认V): "
if /i "%mode_choice%"=="H" set MODE=--headless

:: 代理设置
echo.
echo 是否使用代理?
echo [N] 不使用代理 (默认)
echo [Y] 使用代理
set /p proxy_choice="输入字母: "
if /i "%proxy_choice%"=="Y" (
    set /p PROXY="请输入代理地址 (如 http://127.0.0.1:7890): "
)

echo.
echo ============================================
echo 配置确认:
echo   邮箱服务: %MAILBOX%
echo   浏览器模式: %MODE%
echo   代理: %PROXY%
echo ============================================
echo.
echo 按任意键开始注册...
pause >nul

echo.
echo [启动] 正在启动 Cursor 浏览器注册...
echo.

if defined PROXY (
    python run_cursor_browser_register.py --mailbox %MAILBOX% %MODE% --proxy %PROXY%
) else (
    python run_cursor_browser_register.py --mailbox %MAILBOX% %MODE%
)

echo.
echo ============================================
echo 注册流程结束
echo ============================================
echo.
echo 按任意键退出...
pause >nul
