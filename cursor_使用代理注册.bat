@echo off
chcp 65001 >nul
title Cursor 注册 - 使用代理模式
cd /d "E:\API获取工具\auto-register-tools\any-auto-register"

echo ============================================
echo    Cursor 注册 - 代理模式
echo ============================================
echo.
echo 提示：如果遇到 Turnstile 验证失败，
echo       请使用代理/VPN更换IP后重试
echo.

:: 代理设置
set PROXY=
echo 请输入代理地址（直接回车跳过）:
echo 格式: http://127.0.0.1:7890 或 socks5://127.0.0.1:1080
echo.
set /p PROXY="代理地址: "

echo.
echo 请选择邮箱服务:
echo [1] GPTMail (推荐)
echo [2] TempMail.lol
echo.
set /p MAILBOX="选择 (1-2，默认1): "

if "%MAILBOX%"=="2" (
    set MAILBOX_ARG=--mailbox tempmail_lol
) else (
    set MAILBOX_ARG=--mailbox gptmail
)

echo.
echo ============================================
echo 启动注册...
echo 看到浏览器后，如果 Turnstile 卡住，
echo 请手动点击 checkbox！
echo ============================================
echo.

if defined PROXY (
    python run_cursor_browser_register.py --visual %MAILBOX_ARG% --proxy %PROXY%
) else (
    python run_cursor_browser_register.py --visual %MAILBOX_ARG%
)

echo.
echo ============================================
echo 按任意键退出...
pause >nul
