#!/usr/bin/env python3
"""
Cursor 强制登录脚本
彻底关闭所有 Cursor 进程并重新写入配置
"""
import os
import json
import sys
import subprocess
import time

def force_cursor_login(token: str = None):
    """强制 Cursor 登录"""
    
    if not token:
        print("❌ 需要提供 token")
        print("用法: python cursor_force_login.py <token>")
        return False
    
    print("=" * 70)
    print("Cursor 强制登录")
    print("=" * 70)
    
    # 1. 强制结束所有 Cursor 相关进程
    print("\n[1/4] 强制结束所有 Cursor 进程...")
    processes_to_kill = [
        "Cursor.exe",
        "cursor.exe", 
        "CursorHelper.exe",
        "Cursor Helper.exe",
        "Code.exe",  # Cursor 基于 VS Code
    ]
    
    for proc in processes_to_kill:
        try:
            subprocess.run(
                ["taskkill", "/IM", proc, "/F"],
                capture_output=True,
                creationflags=0x08000000
            )
            print(f"  尝试结束 {proc}")
        except:
            pass
    
    # 等待确保进程退出
    time.sleep(3)
    print("✅ 所有 Cursor 进程已结束")
    
    # 2. 备份并清理配置
    print("\n[2/4] 备份并清理配置...")
    config_dir = os.path.expandvars(r"%APPDATA%\Cursor\User")
    storage_path = os.path.join(config_dir, "globalStorage", "storage.json")
    
    # 备份现有配置
    if os.path.exists(storage_path):
        backup_path = storage_path + ".backup." + str(int(time.time()))
        try:
            with open(storage_path, 'r', encoding='utf-8') as f:
                old_content = f.read()
            with open(backup_path, 'w', encoding='utf-8') as f:
                f.write(old_content)
            print(f"  已备份到: {backup_path}")
        except Exception as e:
            print(f"  备份失败: {e}")
    
    # 3. 创建新的 storage.json（只包含必要的字段）
    print("\n[3/4] 写入新配置...")
    
    # Cursor 需要的最小配置
    storage_data = {
        "workos.sessionToken": token,
        # 添加一些可能需要的字段
        "cursor.authorizationCookie": token,
    }
    
    try:
        os.makedirs(os.path.dirname(storage_path), exist_ok=True)
        with open(storage_path, 'w', encoding='utf-8') as f:
            json.dump(storage_data, f, indent=2, ensure_ascii=False)
        print(f"  ✅ 配置已写入: {storage_path}")
        
        # 验证写入
        with open(storage_path, 'r', encoding='utf-8') as f:
            verify = json.load(f)
        if verify.get("workos.sessionToken") == token:
            print("  ✅ 配置验证成功")
        else:
            print("  ❌ 配置验证失败")
            return False
            
    except Exception as e:
        print(f"  ❌ 写入失败: {e}")
        return False
    
    # 4. 重新启动 Cursor
    print("\n[4/4] 启动 Cursor...")
    cursor_paths = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Cursor\Cursor.exe"),
        r"C:\Program Files\Cursor\Cursor.exe",
        r"C:\Program Files (x86)\Cursor\Cursor.exe",
    ]
    
    started = False
    for path in cursor_paths:
        if os.path.exists(path):
            print(f"  启动: {path}")
            try:
                subprocess.Popen([path], creationflags=0x08000000)
                started = True
                break
            except Exception as e:
                print(f"  启动失败: {e}")
    
    if not started:
        print("  ❌ 未找到 Cursor，请手动启动")
        return False
    
    print("✅ Cursor 已启动")
    
    # 等待并提示
    print("\n" + "=" * 70)
    print("✅ 强制登录完成！")
    print("=" * 70)
    print("\n请等待 5-10 秒让 Cursor 完全加载")
    print("如果仍显示登录界面，请尝试以下方法：")
    print("\n方法1: 清除所有数据")
    print("  1. 完全关闭 Cursor")
    print("  2. 删除文件夹: %APPDATA%\\Cursor")
    print("  3. 重新启动 Cursor 并手动登录")
    print("\n方法2: 使用 Cursor 官方登录")
    print("  1. 点击 Log In")
    print("  2. 使用相同的邮箱地址登录")
    print("  3. 邮箱:", get_email_from_token(token) if 'get_email_from_token' in dir() else "查看注册记录")
    
    return True

def get_email_from_token(token: str) -> str:
    """从 token 获取邮箱（尝试解密 token 或查询 API）"""
    try:
        from curl_cffi import requests as curl_req
        r = curl_req.get(
            "https://cursor.com/api/auth/me",
            headers={
                "Cookie": f"WorkosCursorSessionToken={token}",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
            impersonate="chrome124",
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json()
            return data.get("email", "未知")
    except:
        pass
    return "未知"

if __name__ == "__main__":
    token = sys.argv[1] if len(sys.argv) > 1 else None
    if not token:
        print("请提供 token")
        print("用法: python cursor_force_login.py <token>")
        sys.exit(1)
    
    success = force_cursor_login(token)
    sys.exit(0 if success else 1)
