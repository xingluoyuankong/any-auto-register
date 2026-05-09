@echo off
echo ============================================
echo    安装 Cursor 桌面自动化依赖
echo ============================================
echo.

echo 正在安装必要的依赖库...
echo.

:: 安装 pyautogui
pip install pyautogui

:: 安装 pywin32 (用于 Windows API 访问)
pip install pywin32

:: 安装 pywinauto (Windows 应用自动化)
pip install pywinauto

echo.
echo ============================================
echo 依赖安装完成！
echo ============================================
echo.
pause
