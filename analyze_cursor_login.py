#!/usr/bin/env python3
"""
分析 Cursor 登录流程的工具
通过截图和界面分析真实的登录步骤
"""
import os
import sys
import time
import subprocess
import psutil
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def find_cursor_exe():
    """查找 Cursor 可执行文件"""
    paths = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Cursor\Cursor.exe"),
        os.path.expandvars(r"%PROGRAMFILES%\Cursor\Cursor.exe"),
        os.path.expandvars(r"%PROGRAMFILES(X86)%\Cursor\Cursor.exe"),
    ]
    
    for path in paths:
        if os.path.exists(path):
            return path
    return None

def is_cursor_running():
    """检查 Cursor 是否正在运行"""
    for proc in psutil.process_iter(['pid', 'name', 'exe']):
        try:
            if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                exe_path = proc.info.get('exe', '').lower() if proc.info.get('exe') else ''
                if 'cursor' in exe_path:
                    return True, proc.info['pid']
        except:
            continue
    return False, None

def launch_cursor():
    """启动 Cursor"""
    cursor_exe = find_cursor_exe()
    if not cursor_exe:
        print("❌ 未找到 Cursor 可执行文件")
        return False
    
    print(f"启动 Cursor: {cursor_exe}")
    subprocess.Popen([cursor_exe])
    return True

def capture_login_flow():
    """捕获登录流程"""
    print("=" * 60)
    print("Cursor 登录流程分析工具")
    print("=" * 60)
    
    # 检查 Cursor 是否已运行
    running, pid = is_cursor_running()
    if running:
        print(f"✅ Cursor 已在运行 (PID: {pid})")
    else:
        print("⚠️ Cursor 未运行，正在启动...")
        if not launch_cursor():
            print("❌ 启动失败")
            return
        print("✅ Cursor 已启动")
    
    print("\n" + "=" * 60)
    print("请手动执行以下步骤，我将记录每个步骤：")
    print("=" * 60)
    
    steps = []
    
    while True:
        print("\n当前步骤：")
        print("1. 打开 Cursor 登录界面")
        print("2. 点击 'Log In' 按钮")
        print("3. 输入邮箱")
        print("4. 点击 'Continue' 或按 Enter")
        print("5. 等待验证码")
        print("6. 输入验证码")
        print("7. 完成登录")
        print("\n请输入当前步骤的描述（或输入 'done' 完成）：")
        
        step_desc = input("> ").strip()
        
        if step_desc.lower() == 'done':
            break
        
        if step_desc:
            timestamp = datetime.now().strftime("%H:%M:%S")
            steps.append({
                "time": timestamp,
                "description": step_desc
            })
            print(f"✅ 已记录步骤 {len(steps)}: {step_desc}")
    
    print("\n" + "=" * 60)
    print("登录流程分析结果：")
    print("=" * 60)
    
    for i, step in enumerate(steps, 1):
        print(f"{i}. [{step['time']}] {step['description']}")
    
    # 生成自动化代码建议
    print("\n" + "=" * 60)
    print("自动化实现建议：")
    print("=" * 60)
    
    print("基于以上分析，建议的自动化流程：")
    print("1. 检测 Cursor 窗口")
    print("2. 激活窗口")
    
    for i, step in enumerate(steps, 1):
        print(f"{i+2}. {step['description']}")
    
    # 保存分析结果
    with open("cursor_login_analysis.txt", "w", encoding="utf-8") as f:
        f.write("Cursor 登录流程分析\n")
        f.write("=" * 40 + "\n\n")
        
        for i, step in enumerate(steps, 1):
            f.write(f"{i}. [{step['time']}] {step['description']}\n")
    
    print("\n✅ 分析结果已保存到 cursor_login_analysis.txt")

def main():
    try:
        capture_login_flow()
    except KeyboardInterrupt:
        print("\n\n分析已取消")
    except Exception as e:
        print(f"\n❌ 分析失败: {e}")

if __name__ == "__main__":
    main()
