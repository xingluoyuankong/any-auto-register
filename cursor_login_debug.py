#!/usr/bin/env python3
"""
Cursor 登录调试工具
检查 Cursor 实际需要的登录字段
"""
import os
import json
import sys

def check_cursor_storage():
    """检查 Cursor 的 storage.json"""
    storage_path = os.path.expandvars(r"%APPDATA%\Cursor\User\globalStorage\storage.json")
    
    print("=" * 70)
    print("Cursor 登录调试")
    print("=" * 70)
    
    if os.path.exists(storage_path):
        print(f"\n[✓] Storage 文件存在: {storage_path}")
        try:
            with open(storage_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            print(f"\n[当前内容]:")
            for key, value in data.items():
                if 'token' in key.lower() or 'auth' in key.lower() or 'cursor' in key.lower():
                    display_value = str(value)[:50] + "..." if len(str(value)) > 50 else str(value)
                    print(f"  {key}: {display_value}")
            
            # 检查必要的字段
            token_fields = [
                "workos.sessionToken",
                "cursor.authorizationCookie",
                "cursor.accessToken",
                "cursor.refreshToken",
                "cursor.user",
            ]
            
            print(f"\n[字段检查]:")
            for field in token_fields:
                if field in data:
                    print(f"  [✓] {field}: 存在 (长度: {len(str(data[field]))})")
                else:
                    print(f"  [✗] {field}: 不存在")
            
            # 检查其他可能的字段
            print(f"\n[其他相关字段]:")
            for key in sorted(data.keys()):
                if any(x in key.lower() for x in ['auth', 'token', 'login', 'session', 'cursor', 'workos']):
                    if key not in token_fields:
                        value = data[key]
                        display = str(value)[:40] + "..." if len(str(value)) > 40 else str(value)
                        print(f"  {key}: {display}")
            
        except Exception as e:
            print(f"[✗] 读取失败: {e}")
    else:
        print(f"[✗] Storage 文件不存在: {storage_path}")
    
    # 建议
    print("\n" + "=" * 70)
    print("建议")
    print("=" * 70)
    print("""
Cursor 桌面应用可能已经不再支持直接写入 token 自动登录。

替代方案:
1. 手动登录（最简单）
   - 点击 Log In
   - 邮箱: rupert7ead07@ut.dogmrp.com  
   - 去邮箱获取验证码
   - 登录后即可使用

2. 使用浏览器方式（token 仍然有效）
   - 在浏览器中访问 https://cursor.com
   - 使用相同的邮箱登录
   - 在浏览器中使用 Cursor Web 版本

3. 检查 Cursor 官方文档
   - 可能需要在 storage.json 中添加其他字段
   - 可能需要使用新的认证机制

当前 token 是有效的，可以在 API 调用中使用：
   WorkosCursorSessionToken=user_01KR5GTVVV2MG2DYH0S8RRME80ec399ad8d
""")

if __name__ == "__main__":
    check_cursor_storage()
