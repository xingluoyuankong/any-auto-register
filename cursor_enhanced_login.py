#!/usr/bin/env python3
"""
Cursor 增强登录脚本 - 尝试多种方法写入 token
"""
import os
import json
import sqlite3
import subprocess
import time

def enhanced_cursor_login(token: str, email: str = None):
    """使用多种方法尝试让 Cursor 自动登录"""
    
    print("=" * 70)
    print("Cursor 增强登录")
    print("=" * 70)
    
    # 1. 完全关闭 Cursor
    print("\n[1/6] 强制关闭所有 Cursor 进程...")
    for proc in ["Cursor.exe", "cursor.exe", "Cursor Helper.exe"]:
        try:
            subprocess.run(["taskkill", "/IM", proc, "/F"], capture_output=True)
        except:
            pass
    time.sleep(3)
    
    # 2. 备份并清理配置
    print("\n[2/6] 备份配置...")
    storage_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\storage.json')
    if os.path.exists(storage_path):
        backup_path = storage_path + ".backup." + str(int(time.time()))
        with open(storage_path, 'r') as f:
            old_content = f.read()
        with open(backup_path, 'w') as f:
            f.write(old_content)
        print(f"已备份到: {backup_path}")
    
    # 3. 方法 A: 写入 storage.json (多种格式)
    print("\n[3/6] 方法 A: 写入 storage.json...")
    
    # 准备多种格式的配置
    auth_cookie_data = {
        "token": token,
        "email": email or "",
        "provider": "workos"
    }
    
    storage_data = {
        # 基本 token
        "workos.sessionToken": token,
        
        # 方法 1: 简单字符串
        "cursor.authorizationCookie": token,
        
        # 方法 2: JSON 字符串
        "cursor.authorizationCookieJSON": json.dumps(auth_cookie_data),
        
        # 方法 3: 添加其他可能的字段
        "cursor.accessToken": token,
        "cursor.refreshToken": token,
        "cursor.user": json.dumps({"email": email or "", "id": token.split("_")[1] if "_" in token else ""}),
        
        # 方法 4: 添加认证状态
        "cursor.isAuthenticated": True,
        "cursor.authProvider": "workos",
        
        # 机器 ID (保留原有的)
        "telemetry.machineId": "ee8acefc46fed0a7f2c1d90fcddb92fa54d3053f34b5c5bf37068d2403f437bc",
        "telemetry.macMachineId": "2bc24b666f435a20c886cd2f23592adce8d5b76feaf03d39ab0dd79921db79cc",
        "telemetry.sqmId": "{73B0810D-586C-4E36-8212-0FB19801421A}",
        "telemetry.devDeviceId": "3c92e557-ea18-494f-b11d-4a9c5641f5b8",
    }
    
    try:
        os.makedirs(os.path.dirname(storage_path), exist_ok=True)
        with open(storage_path, 'w', encoding='utf-8') as f:
            json.dump(storage_data, f, indent=2, ensure_ascii=False)
        print("✅ storage.json 写入成功")
    except Exception as e:
        print(f"❌ storage.json 写入失败: {e}")
    
    # 4. 方法 B: 在 state.vscdb 中写入
    print("\n[4/6] 方法 B: 在 state.vscdb 中写入...")
    db_path = os.path.expandvars(r'%APPDATA%\Cursor\User\globalStorage\state.vscdb')
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 尝试写入 ItemTable
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO ItemTable (key, value) 
                VALUES (?, ?)
            ''', ('cursorAuth/workosSessionToken', token))
            print("✅ 写入 ItemTable: cursorAuth/workosSessionToken")
        except Exception as e:
            print(f"⚠️ 写入 ItemTable 失败: {e}")
        
        # 尝试写入 cursorDiskKV
        try:
            cursor.execute('''
                INSERT OR REPLACE INTO cursorDiskKV (key, value) 
                VALUES (?, ?)
            ''', ('auth/workosSessionToken', token))
            print("✅ 写入 cursorDiskKV: auth/workosSessionToken")
        except Exception as e:
            print(f"⚠️ 写入 cursorDiskKV 失败: {e}")
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"❌ 数据库操作失败: {e}")
    
    # 5. 等待并启动 Cursor
    print("\n[5/6] 等待文件系统同步...")
    time.sleep(2)
    
    # 6. 启动 Cursor
    print("\n[6/6] 启动 Cursor...")
    cursor_paths = [
        os.path.expandvars(r'%LOCALAPPDATA%\Programs\Cursor\Cursor.exe'),
        r'C:\Program Files\Cursor\Cursor.exe',
    ]
    
    for path in cursor_paths:
        if os.path.exists(path):
            print(f"启动: {path}")
            subprocess.Popen([path], creationflags=0x08000000)
            break
    else:
        print("❌ 未找到 Cursor，请手动启动")
    
    print("\n" + "=" * 70)
    print("✅ 增强登录完成！")
    print("=" * 70)
    print("\n请等待 5-10 秒看 Cursor 是否自动登录")
    print("如果仍然显示登录界面，请尝试点击 'Log In' -> 'Continue with Email'")
    print(f"邮箱: {email or '请查看注册记录'}")

if __name__ == "__main__":
    import sys
    token = sys.argv[1] if len(sys.argv) > 1 else None
    email = sys.argv[2] if len(sys.argv) > 2 else None
    
    if not token:
        print("请提供 token")
        print("用法: python cursor_enhanced_login.py <token> [email]")
        sys.exit(1)
    
    enhanced_cursor_login(token, email)
