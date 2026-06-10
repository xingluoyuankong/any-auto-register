@echo off
chcp 65001 >nul
echo ==========================================
echo Any Auto Register - Windows 快速设置
echo ==========================================
echo.

:: 检查 Python 版本
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.12+
    echo 下载地址: https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] 创建虚拟环境...
python -m venv .venv
if errorlevel 1 (
    echo [错误] 创建虚拟环境失败
    pause
    exit /b 1
)

echo [2/4] 激活虚拟环境...
call .venv\Scripts\activate.bat

echo [3/4] 安装 Python 依赖...
pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 安装依赖失败
    pause
    exit /b 1
)

echo [4/4] 初始化数据库...
python -c "from core.db import init_db; init_db()"

echo.
echo ==========================================
echo 设置完成！
echo ==========================================
echo.
echo 启动命令:
echo   .venv\Scripts\python -m uvicorn main:app --port 8000
echo.
echo 或使用启动脚本:
echo   启动-any-auto-register.bat
echo.
pause
