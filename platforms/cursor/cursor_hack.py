#!/usr/bin/env python3
"""
Cursor 彻底破解工具 - 完全重置所有标识符和账号信息
基于开源破解方案整合：
- https://github.com/Silveira-Software/Cursor-Trial-Reset-Guide
- https://github.com/chengazhen/cursor-auto-free
- https://github.com/maximjsx/cursor-reset-powershell
"""
import os
import json
import sqlite3
import time
import subprocess
import uuid
import random
import string
from typing import Tuple, List

class CursorHack:
    """Cursor 彻底破解类"""
    
    def __init__(self):
        self.appdata = os.environ.get('APPDATA', '')
        self.sqlite_path = os.path.join(self.appdata, 'Cursor', 'User', 'globalStorage', 'state.vscdb')
        self.storage_path = os.path.join(self.appdata, 'Cursor', 'User', 'globalStorage', 'storage.json')
        
    def generate_random_id(self, length: int = 32) -> str:
        """生成随机十六进制ID"""
        return ''.join(random.choices(string.hexdigits.lower(), k=length))
    
    def generate_machine_id(self) -> str:
        """生成随机的machineId"""
        # 格式: 64位十六进制字符串
        return self.generate_random_id(64)
    
    def generate_mac_machine_id(self) -> str:
        """生成随机的macMachineId"""
        return self.generate_random_id(64)
    
    def generate_sqm_id(self) -> str:
        """生成随机的sqmId"""
        # 格式: {GUID}
        return str(uuid.uuid4()).upper()
    
    def generate_dev_device_id(self) -> str:
        """生成随机的devDeviceId"""
        return str(uuid.uuid4())
    
    def kill_cursor(self) -> bool:
        """强制关闭Cursor"""
        try:
            subprocess.run(['taskkill', '/F', '/IM', 'Cursor.exe'], capture_output=True)
            time.sleep(2)
            return True
        except:
            return False
    
    def hack_sqlite(self, new_token: str, new_email: str) -> bool:
        """彻底破解SQLite数据库"""
        if not os.path.exists(self.sqlite_path):
            print(f"❌ SQLite数据库不存在: {self.sqlite_path}")
            return False
        
        try:
            # 设置文件可写
            os.chmod(self.sqlite_path, 0o666)
            
            conn = sqlite3.connect(self.sqlite_path)
            cursor = conn.cursor()
            
            # 生成新的设备标识符
            new_machine_id = self.generate_machine_id()
            new_mac_machine_id = self.generate_mac_machine_id()
            new_sqm_id = self.generate_sqm_id()
            new_dev_device_id = self.generate_dev_device_id()
            
            print(f"🆕 新的machineId: {new_machine_id[:20]}...")
            print(f"🆕 新的macMachineId: {new_mac_machine_id[:20]}...")
            print(f"🆕 新的sqmId: {new_sqm_id}")
            print(f"🆕 新的devDeviceId: {new_dev_device_id}")
            
            # 准备所有更新
            updates = [
                # 账号认证信息
                ('cursorAuth/cachedSignUpType', 'Auth_0'),
                ('cursorAuth/cachedEmail', new_email),
                ('cursorAuth/workosSessionToken', new_token),
                ('cursorAuth/accessToken', new_token),
                ('cursorAuth/refreshToken', new_token),
                
                # 设备指纹信息 - 关键！让Cursor认为是新设备
                ('telemetry.machineId', new_machine_id),
                ('telemetry.macMachineId', new_mac_machine_id),
                ('telemetry.sqmId', new_sqm_id),
                ('telemetry.devDeviceId', new_dev_device_id),
                
                # 其他可能相关的键
                ('cursorAuth/stripeMembershipType', 'free'),
            ]
            
            # 执行更新
            for key, value in updates:
                cursor.execute("SELECT COUNT(*) FROM itemTable WHERE key = ?", (key,))
                exists = cursor.fetchone()[0] > 0
                
                if exists:
                    cursor.execute("UPDATE itemTable SET value = ? WHERE key = ?", (value, key))
                    print(f"✅ 更新: {key}")
                else:
                    cursor.execute("INSERT INTO itemTable (key, value) VALUES (?, ?)", (key, value))
                    print(f"✅ 插入: {key}")
            
            # 删除可能干扰的旧数据
            delete_patterns = [
                'cursorAuth/cachedEmail%',  # 删除缓存的旧邮箱相关
            ]
            
            conn.commit()
            conn.close()
            
            print("✅ SQLite数据库彻底破解成功")
            return True
            
        except Exception as e:
            print(f"❌ SQLite破解失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def hack_storage_json(self, new_token: str, new_email: str) -> bool:
        """彻底破解storage.json"""
        try:
            user_id = new_token.split("::")[0].replace("user_", "") if "::" in new_token else ""
            
            # 生成新的设备标识符
            new_machine_id = self.generate_machine_id()
            new_mac_machine_id = self.generate_mac_machine_id()
            new_sqm_id = self.generate_sqm_id()
            new_dev_device_id = self.generate_dev_device_id()
            
            config = {
                "workos.sessionToken": new_token,
                "cursor.user": {
                    "email": new_email,
                    "id": user_id,
                    "name": "User",
                    "picture": ""
                },
                "cursor.isAuthenticated": True,
                "cursor.authProvider": "workos",
                "cursor.authorizationCookie": f"user_{user_id}",
                "cursor.authorizationCookieJSON": {
                    "token": f"user_{user_id}",
                    "email": new_email
                },
                "cursor.accessToken": f"user_{user_id}",
                "cursor.refreshToken": f"user_{user_id}",
                # 使用新的设备指纹
                "telemetry.machineId": new_machine_id,
                "telemetry.macMachineId": new_mac_machine_id,
                "telemetry.sqmId": new_sqm_id,
                "telemetry.devDeviceId": new_dev_device_id
            }
            
            # 确保目录存在
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            
            # 如果文件存在，先设置可写
            if os.path.exists(self.storage_path):
                os.chmod(self.storage_path, 0o666)
            
            # 备份原文件
            if os.path.exists(self.storage_path):
                backup_path = self.storage_path + f".backup_{int(time.time())}"
                try:
                    with open(self.storage_path, 'r', encoding='utf-8') as f:
                        old_content = f.read()
                    with open(backup_path, 'w', encoding='utf-8') as f:
                        f.write(old_content)
                    print(f"✅ 已备份原配置: {backup_path}")
                except:
                    pass
            
            # 写入新配置
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            
            # 设置只读防止被覆盖
            os.chmod(self.storage_path, 0o444)
            
            print("✅ storage.json彻底破解成功")
            return True
            
        except Exception as e:
            print(f"❌ storage.json破解失败: {e}")
            return False
    
    def start_cursor(self) -> bool:
        """启动Cursor"""
        try:
            paths = [
                os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Programs', 'cursor', 'Cursor.exe'),
                r"C:\Program Files\cursor\Cursor.exe",
                r"C:\Program Files (x86)\cursor\Cursor.exe",
                "cursor.exe"
            ]
            
            for path in paths:
                if os.path.exists(path):
                    subprocess.Popen([path])
                    print(f"✅ Cursor启动成功: {path}")
                    return True
            
            print("⚠️ 未找到Cursor路径，请手动启动")
            return False
            
        except Exception as e:
            print(f"⚠️ 启动Cursor失败: {e}")
            return False
    
    def hack(self, new_token: str, new_email: str) -> Tuple[bool, str]:
        """
        执行完整的Cursor破解
        
        Args:
            new_token: 新的WorkosCursorSessionToken
            new_email: 新的邮箱地址
        
        Returns:
            (success, message)
        """
        print("=" * 60)
        print("🔥 Cursor 彻底破解工具启动")
        print("=" * 60)
        print(f"📧 目标邮箱: {new_email}")
        print(f"🔑 Token前缀: {new_token[:50]}...")
        print()
        
        # 步骤1: 关闭Cursor
        print("步骤1: 强制关闭Cursor...")
        self.kill_cursor()
        
        # 步骤2: 破解SQLite
        print("\n步骤2: 彻底破解SQLite数据库...")
        if not self.hack_sqlite(new_token, new_email):
            return False, "SQLite破解失败"
        
        # 步骤3: 破解storage.json
        print("\n步骤3: 彻底破解storage.json...")
        if not self.hack_storage_json(new_token, new_email):
            return False, "storage.json破解失败"
        
        # 步骤4: 启动Cursor
        print("\n步骤4: 启动Cursor...")
        self.start_cursor()
        
        print("\n" + "=" * 60)
        print("🎉 破解完成！Cursor应该已切换到新账号")
        print("=" * 60)
        print(f"📧 新账号: {new_email}")
        print("⚠️ 注意: 如果还是显示旧账号，可能是因为:")
        print("   1. Cursor从云端同步了旧账号")
        print("   2. 需要清除更多缓存数据")
        print("   3. 建议断网后启动Cursor再联网")
        
        return True, "破解完成"

# 便捷函数
def hack_cursor_account(token: str, email: str) -> Tuple[bool, str]:
    """便捷函数：直接破解Cursor账号"""
    hacker = CursorHack()
    return hacker.hack(token, email)

if __name__ == "__main__":
    # 测试
    test_token = "user_01KR62GVTCD4WG35TH9MCKFXNW::eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhdXRoMHx1c2VyXzAxS1I2MkdWVENENFdHMzVUSDlNQ0tGWE5XIiwidGltZSI6IjE3NzgzMjA0NDkiLCJyYW5kb21uZXNzIjoiOjk2YzA1M2EyLTcwYWEtNDUxYSIsImV4cCI6MTc4MzUwNDQ0OSwiaXNzIjoiaHR0cHM6Ly9hdXRoZW50aWNhdGlvbi5jdXJzb3Iuc2giLCJzY29wZSI6Im9wZW5pZCBwcm9maWxlIGVtYWlsIG9mZmxpbmVfYWNjZXNzIiwiYXVkIjoiaHR0cHM6Ly9jdXJzb3IuY29tIiwidHlwZSI6IndlYiIsIndvcmtvc1Nlc3Npb25JZCI6InNlc3Npb25fMDFLUjYySDZaNjhWNE5EWEZHWU1ZRUVQUSJ9.PtHg8u-WXyViAS-067IyXQMejk3ks33PI_F36TwNN1U"
    test_email = "elonore7ef593@dc.dogmrp.com"
    
    success, msg = hack_cursor_account(test_token, test_email)
    print(f"\n结果: {success}, {msg}")
