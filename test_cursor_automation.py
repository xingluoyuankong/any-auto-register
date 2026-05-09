#!/usr/bin/env python3
"""测试 Cursor 桌面自动化功能"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platforms.cursor.desktop_automation_v2 import CursorDesktopAutomation

def test_otp_callback():
    """测试验证码回调"""
    print("请手动输入验证码（或按 Enter 跳过）:")
    return input("验证码: ").strip() or None

def main():
    print("=" * 60)
    print("测试 Cursor 桌面自动化登录")
    print("=" * 60)
    
    # 测试邮箱
    email = input("请输入测试邮箱: ").strip()
    if not email:
        print("❌ 需要输入邮箱")
        return
    
    # 创建自动化实例
    automation = CursorDesktopAutomation(
        email=email,
        otp_callback=test_otp_callback,
        log_fn=print
    )
    
    # 执行测试
    print("\n开始测试...")
    result = automation.run_auto_login()
    
    print("\n" + "=" * 60)
    print("测试结果:")
    print("=" * 60)
    if result["success"]:
        print("✅ 测试成功")
        print(f"消息: {result.get('message', '')}")
    else:
        print("❌ 测试失败")
        print(f"错误: {result.get('error', '')}")
    
    print("=" * 60)

if __name__ == "__main__":
    main()
