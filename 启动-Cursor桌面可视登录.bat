@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion

echo ============================================
echo    Cursor 桌面应用可视自动登录
echo ============================================
echo.

:: 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python
    pause
    exit /b 1
)

:: 选择邮箱来源
echo 请选择邮箱来源:
echo 1. GPTMail (默认)
echo 2. TempMail.lol
echo 3. 手动输入验证码
echo.
set /p choice="请选择 (1-3，直接回车默认1): "

if "%choice%"=="" set choice=1
if "%choice%"=="1" set OTP_SOURCE=gptmail
if "%choice%"=="2" set OTP_SOURCE=tempmail
if "%choice%"=="3" set OTP_SOURCE=manual

:: 输入邮箱
echo.
echo 请输入要登录的邮箱地址:
set /p EMAIL="邮箱: "

if "%EMAIL%"=="" (
    echo [错误] 邮箱不能为空
    pause
    exit /b 1
)

echo.
echo ============================================
echo 配置信息:
echo   邮箱: %EMAIL%
echo   验证码来源: %OTP_SOURCE%
echo ============================================
echo.
echo 提示: 请确保 Cursor 登录窗口已经打开并可见
echo.
pause

echo.
echo [启动] 开始桌面自动化登录...
echo.

:: 运行脚本
python cursor_visual_desktop_login.py --email "%EMAIL%" --otp-source %OTP_SOURCE%

if errorlevel 1 (
    echo.
    echo [错误] 登录失败
    echo 可能需要安装依赖库:
    echo   pip install pyautogui pywin32 pywinauto
) else (
    echo.
    echo [完成] 登录流程结束
)

echo.
pause
