@echo off
echo ============================================
echo    重新构建前端（添加新功能到桌面应用）
echo ============================================
echo.

cd /d "%~dp0frontend"

echo [1/3] 安装依赖...
call npm install
if errorlevel 1 (
    echo [错误] npm install 失败
    pause
    exit /b 1
)

echo.
echo [2/3] 构建前端...
call npm run build
if errorlevel 1 (
    echo [错误] 构建失败
    pause
    exit /b 1
)

echo.
echo [3/3] 构建完成！
echo.
echo 现在请完全关闭 Auto Register 应用，然后重新打开
echo.
pause
