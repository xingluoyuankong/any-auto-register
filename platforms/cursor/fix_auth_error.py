#!/usr/bin/env python3
"""
修复Cursor认证错误 - 确保token格式正确
"""
import os
import json
import sqlite3
import subprocess
import time

def fix_auth_error():
    """修复认证错误"""
    
    # 路径
    appdata = os.environ.get('APPDATA', '')
    sqlite_path = os.path.join(appdata, 'Cursor', 'User', 'globalStorage', 'state.vscdb')
    storage_path = os.path.join(appdata, 'Cursor', 'User', 'globalStorage', 'storage.json')
    
    print("🔧 开始修复认证错误...")
    
    # 1. 关闭Cursor
    try:
        subprocess.run(['taskkill', '/F', '/IM', 'Cursor.exe'], capture_output=True)
        time.sleep(2)
        print("✅ 已关闭Cursor")
    except:
        pass
    
    # 2. 检查并修复SQLite
    if os.path.exists(sqlite_path):
        try:
            os.chmod(sqlite_path, 0o666)
            conn = sqlite3.connect(sqlite_path)
            cursor = conn.cursor()
            
            # 检查当前的workosSessionToken
            cursor.execute("SELECT value FROM itemTable WHERE key = 'cursorAuth/workosSessionToken';")
            result = cursor.fetchone()
            if result:
                current_token = result[0]
                print(f"🔍 当前token: {current_token[:50]}...")
                
                # 如果token是简单的'test_token'，需要换成真实格式
                if current_token == 'test_token' or not current_token.startswith('user_'):
                    print("⚠️ Token格式不正确！")
                    print("💡 请提供真实的WorkosCursorSessionToken（格式: user_xxxxx::eyJhbGciOiJIUzI1...）")
                else:
                    print("✅ Token格式看起来正确")
            
            # 删除可能导致问题的缓存
            delete_keys = [
                'cursorAuth/stripeMembershipType',
            ]
            for key in delete_keys:
                cursor.execute("DELETE FROM itemTable WHERE key = ?", (key,))
            
            conn.commit()
            conn.close()
            print("✅ SQLite修复完成")
            
        except Exception as e:
            print(f"❌ SQLite修复失败: {e}")
    
    # 3. 检查storage.json
    if os.path.exists(storage_path):
        try:
            os.chmod(storage_path, 0o666)
            with open(storage_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            token = config.get('workos.sessionToken', '')
            email = config.get('cursor.user', {}).get('email', '')
            
            print(f"🔍 storage.json中的账号: {email}")
            print(f"🔍 storage.json中的token: {token[:50]}...")
            
            if token == 'test_token' or not token.startswith('user_'):
                print("⚠️ storage.json中的token格式不正确！")
            
            # 设置只读
            os.chmod(storage_path, 0o444)
            
        except Exception as e:
            print(f"❌ storage.json检查失败: {e}")
    
    print("\n📋 诊断结果:")
    print("账号切换已成功（显示user@example.com）")
    print("但认证失败，可能是因为:")
    print("1. Token格式不正确（不是有效的WorkosCursorSessionToken）")
    print("2. 需要在Cursor中手动登录验证")
    print("3. 该token可能已经过期")
    
    print("\n💡 建议解决方案:")
    print("1. 在工具中使用真实的、未过期的token")
    print("2. 或者尝试点击Cursor左下角的账号，重新登录")

if __name__ == "__main__":
    fix_auth_error()
