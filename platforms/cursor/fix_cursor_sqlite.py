#!/usr/bin/env python3
"""
彻底修复Cursor账号切换 - 修改SQLite数据库
Cursor真正使用SQLite数据库存储账号信息，不是storage.json
"""
import os
import json
import sqlite3
import time
import subprocess
from typing import Dict, Optional, Tuple

def get_cursor_sqlite_path() -> str:
    """获取Cursor SQLite数据库路径"""
    return os.path.expandvars(r"%APPDATA%\Cursor\User\globalStorage\state.vscdb")

def get_cursor_storage_path() -> str:
    """获取Cursor storage.json路径"""
    return os.path.expandvars(r"%APPDATA%\Cursor\User\globalStorage\storage.json")

def kill_cursor_processes():
    """强制关闭所有Cursor进程"""
    try:
        subprocess.run(['taskkill', '/F', '/IM', 'Cursor.exe'], capture_output=True)
        time.sleep(2)
        return True
    except:
        return False

def update_sqlite_account(token: str, email: str) -> bool:
    """更新SQLite数据库中的账号信息"""
    sqlite_path = get_cursor_sqlite_path()
    
    if not os.path.exists(sqlite_path):
        print(f"SQLite数据库不存在: {sqlite_path}")
        return False
    
    try:
        # 确保数据库文件可写
        os.chmod(sqlite_path, 0o666)
        
        # 连接到SQLite数据库
        conn = sqlite3.connect(sqlite_path)
        cursor = conn.cursor()
        
        # 查看表结构
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        print(f"找到表: {[table[0] for table in tables]}")
        
        # 查看itemTable表的内容（注意：表名是小写的itemTable）
        cursor.execute("SELECT key, value FROM itemTable WHERE key LIKE '%auth%' OR key LIKE '%token%' OR key LIKE '%session%';")
        auth_rows = cursor.fetchall()
        print(f"认证相关行: {len(auth_rows)}条")
        for key, value in auth_rows[:5]:  # 只显示前5条
            print(f"  {key}: {str(value)[:50]}...")
        
        # 更新或插入认证相关的键值
        user_id = token.split("::")[0].replace("user_", "")
        
        # 需要更新的键（正确的键名格式是cursorAuth/xxx）
        updates = [
            ('cursorAuth/cachedSignUpType', 'Auth_0'),
            ('cursorAuth/cachedEmail', email),
            ('cursorAuth/workosSessionToken', token),  # 这是最关键的键！
            ('cursorAuth/accessToken', token),
            ('cursorAuth/refreshToken', token),
        ]
        
        for key, value in updates:
            # 检查键是否存在
            cursor.execute("SELECT COUNT(*) FROM itemTable WHERE key = ?", (key,))
            exists = cursor.fetchone()[0] > 0
            
            if exists:
                # 更新现有键
                cursor.execute("UPDATE itemTable SET value = ? WHERE key = ?", (value, key))
                print(f"✅ 更新 {key}")
            else:
                # 插入新键
                cursor.execute("INSERT INTO itemTable (key, value) VALUES (?, ?)", (key, value))
                print(f"✅ 插入 {key}")
        
        # 提交更改
        conn.commit()
        conn.close()
        
        print("✅ SQLite数据库更新成功")
        return True
        
    except Exception as e:
        print(f"❌ SQLite数据库更新失败: {e}")
        return False

def update_storage_json(token: str, email: str) -> bool:
    """更新storage.json文件"""
    storage_path = get_cursor_storage_path()
    
    try:
        user_id = token.split("::")[0].replace("user_", "")
        
        # 创建完整的配置
        config = {
            "workos.sessionToken": token,
            "cursor.user": {
                "email": email,
                "id": user_id,
                "name": "User",
                "picture": ""
            },
            "cursor.isAuthenticated": True,
            "cursor.authProvider": "workos",
            "cursor.authorizationCookie": f"user_{user_id}",
            "cursor.authorizationCookieJSON": {
                "token": f"user_{user_id}",
                "email": email
            },
            "cursor.accessToken": f"user_{user_id}",
            "cursor.refreshToken": f"user_{user_id}",
            "telemetry.machineId": "ee8acefc46fed0a7f2c1d90fcddb92fa54d3053f34b5c5bf37068d2403f437bc",
            "telemetry.macMachineId": "2bc24b666f435a20c886cd2f23592adce8d5b76feaf03d39ab0dd79921db79cc",
            "telemetry.sqmId": "{73B0810D-586C-4E36-8212-0FB19801421A}",
            "telemetry.devDeviceId": "3c92e557-ea18-494f-b11d-4a9c5641f5b8"
        }
        
        # 确保目录存在
        os.makedirs(os.path.dirname(storage_path), exist_ok=True)
        
        # 确保文件可写
        if os.path.exists(storage_path):
            os.chmod(storage_path, 0o666)
        
        # 备份原文件
        if os.path.exists(storage_path):
            backup_path = storage_path + f".backup_{int(time.time())}"
            with open(storage_path, 'r', encoding='utf-8') as f:
                backup_content = f.read()
            with open(backup_path, 'w', encoding='utf-8') as f:
                f.write(backup_content)
        
        # 写入新配置
        with open(storage_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        
        # 设置只读
        os.chmod(storage_path, 0o444)
        
        print("✅ storage.json更新成功")
        return True
        
    except Exception as e:
        print(f"❌ storage.json更新失败: {e}")
        return False

def fix_cursor_account_switch(token: str, email: str) -> Tuple[bool, str]:
    """彻底修复Cursor账号切换"""
    print("🔧 开始彻底修复Cursor账号切换")
    print("=" * 50)
    
    # 1. 强制关闭Cursor
    print("步骤1: 强制关闭Cursor进程...")
    if not kill_cursor_processes():
        print("⚠️ 关闭进程时出现问题")
    
    # 2. 更新SQLite数据库
    print("步骤2: 更新SQLite数据库...")
    if not update_sqlite_account(token, email):
        return False, "SQLite数据库更新失败"
    
    # 3. 更新storage.json
    print("步骤3: 更新storage.json...")
    if not update_storage_json(token, email):
        return False, "storage.json更新失败"
    
    # 4. 启动Cursor
    print("步骤4: 启动Cursor...")
    try:
        # 尝试多种启动方式
        cursor_paths = [
            r"C:\Users\%USERNAME%\AppData\Local\Programs\cursor\Cursor.exe",
            r"C:\Program Files\cursor\Cursor.exe",
            r"C:\Program Files (x86)\cursor\Cursor.exe",
            "cursor.exe",
            "cursor"
        ]
        
        started = False
        for path in cursor_paths:
            try:
                expanded_path = os.path.expandvars(path)
                if os.path.exists(expanded_path):
                    subprocess.Popen([expanded_path])
                    print(f"✅ Cursor启动成功: {expanded_path}")
                    started = True
                    break
                else:
                    # 尝试直接命令
                    subprocess.Popen([path])
                    print(f"✅ Cursor启动成功: {path}")
                    started = True
                    break
            except:
                continue
        
        if not started:
            print("⚠️ 未找到Cursor，请手动启动")
    except Exception as e:
        print(f"⚠️ 启动Cursor失败: {e}")
    
    print("✅ 彻底修复完成！")
    print(f"📧 目标邮箱: {email}")
    print(f"🔑 Token: {token[:50]}...")
    
    return True, "账号切换修复成功"

if __name__ == "__main__":
    # 测试修复功能
    test_token = "user_01KR62GVTCD4WG35TH9MCKFXNW::eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhdXRoMHx1c2VyXzAxS1I2MkdWVENENFdHMzVUSDlNQ0tGWE5XIiwidGltZSI6IjE3NzgzMjA0NDkiLCJyYW5kb21uZXNzIjoiOjk2YzA1M2EyLTcwYWEtNDUxYSIsImV4cCI6MTc4MzUwNDQ0OSwiaXNzIjoiaHR0cHM6Ly9hdXRoZW50aWNhdGlvbi5jdXJzb3Iuc2giLCJzY29wZSI6Im9wZW5pZCBwcm9maWxlIGVtYWlsIG9mZmxpbmVfYWNjZXNzIiwiYXVkIjoiaHR0cHM6Ly9jdXJzb3IuY29tIiwidHlwZSI6IndlYiIsIndvcmtvc1Nlc3Npb25JZCI6InNlc3Npb25fMDFLUjYySDZaNjhWNE5EWEZHWU1ZRUVQUSJ9.PtHg8u-WXyViAS-067IyXQMejk3ks33PI_F36TwNN1U"
    test_email = "elonore7ef593@dc.dogmrp.com"
    
    success, message = fix_cursor_account_switch(test_token, test_email)
    print(f"\n🎯 测试结果: {message}")
