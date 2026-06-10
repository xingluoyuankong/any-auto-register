@echo off
cd /d "E:\API获取工具\auto-register-tools\any-auto-register"
".venv\Scripts\python.exe" -m uvicorn main:app --host 0.0.0.0 --port 8000
pause
