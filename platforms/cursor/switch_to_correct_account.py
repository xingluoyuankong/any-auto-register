#!/usr/bin/env python3
"""
切换到正确的账号 - elonore7ef593@dc.dogmrp.com
"""
import sys
sys.path.insert(0, 'E:\\API获取工具\\auto-register-tools\\any-auto-register')

from platforms.cursor.cursor_hack import hack_cursor_account

def switch_to_elonore_account():
    """切换到elonore7ef593@dc.dogmrp.com账号"""
    
    # 目标账号信息
    target_email = "elonore7ef593@dc.dogmrp.com"
    target_token = "user_01KR62GVTCD4WG35TH9MCKFXNW::eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJhdXRoMHx1c2VyXzAxS1I2MkdWVENENFdHMzVUSDlNQ0tGWE5XIiwidGltZSI6IjE3NzgzMjA0NDkiLCJyYW5kb21uZXNzIjoiOjk2YzA1M2EyLTcwYWEtNDUxYSIsImV4cCI6MTc4MzUwNDQ0OSwiaXNzIjoiaHR0cHM6Ly9hdXRoZW50aWNhdGlvbi5jdXJzb3Iuc2giLCJzY29wZSI6Im9wZW5pZCBwcm9maWxlIGVtYWlsIG9mZmxpbmVfYWNjZXNzIiwiYXVkIjoiaHR0cHM6Ly9jdXJzb3IuY29tIiwidHlwZSI6IndlYiIsIndvcmtvc1Nlc3Npb25JZCI6InNlc3Npb25fMDFLUjYySDZaNjhWNE5EWEZHWU1ZRUVQUSJ9.PtHg8u-WXyViAS-067IyXQMejk3ks33PI_F36TwNN1U"
    
    print("=" * 60)
    print("🎯 切换到目标账号")
    print("=" * 60)
    print(f"📧 目标邮箱: {target_email}")
    print(f"🔑 Token: {target_token[:50]}...")
    print()
    
    # 执行切换
    success, message = hack_cursor_account(target_token, target_email)
    
    if success:
        print("\n" + "=" * 60)
        print("✅ 切换完成！")
        print(f"📧 账号应该显示为: {target_email}")
        print("=" * 60)
        print("\n⚠️ 如果显示的还是user@example.com，说明：")
        print("1. Token可能已经过期")
        print("2. 需要在Cursor中重新登录")
        print("\n💡 建议：")
        print("1. 先断网，再点击切换")
        print("2. 等Cursor启动后，再联网")
        print("3. 或者直接在Cursor中登录elonore7ef593@dc.dogmrp.com")
    else:
        print(f"\n❌ 切换失败: {message}")
    
    return success

if __name__ == "__main__":
    switch_to_elonore_account()
