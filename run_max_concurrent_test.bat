@echo off
chcp 65001 >nul
title  Windsurf 邮箱服务最大并发测试
echo ============================================================
echo 🔥 Windsurf 注册 - 最大并发免费邮箱服务测试
echo ============================================================
echo.
echo 选择测试模式：
echo   1. 快速健康检查 (只测试邮箱创建，30并发，15秒超时)
echo   2. 完整Windsurf测试 (测试OTP收发，50并发，180秒超时)
echo   3. 分析已有结果 (生成修复建议报告)
echo.
set /p choice="请输入选项 (1/2/3): "

if "%choice%"=="1" goto quick_check
if "%choice%"=="2" goto full_test
if "%choice%"=="3" goto analyze

echo 无效选项，退出...
pause
exit /b

:quick_check
echo.
echo ============================================================
echo 🚀 启动快速健康检查...
echo ============================================================
python quick_email_health_check.py
echo.
echo 按任意键分析结果...
pause >nul
python analyze_email_test_results.py
goto end

:full_test
echo.
echo ============================================================
echo 🚀 启动完整Windsurf测试 (这可能需要几分钟)...
echo ============================================================
echo ⚠️ 注意：这将真实地向Windsurf发送OTP请求
set /p confirm="确认继续? (y/n): "
if /i not "%confirm%"=="y" goto end

python max_concurrent_windsurf_email_test.py
echo.
echo 按任意键分析结果...
pause >nul
python analyze_email_test_results.py
goto end

:analyze
echo.
echo ============================================================
echo 📊 分析测试结果...
echo ============================================================
python analyze_email_test_results.py
goto end

:end
echo.
echo ============================================================
echo ✅ 操作完成！
echo ============================================================
pause
