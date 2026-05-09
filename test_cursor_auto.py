#!/usr/bin/env python3
"""自动测试 Cursor 桌面自动化功能"""
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platforms.cursor.desktop_automation_v2 import CursorDesktopAutomation

def mock_otp_callback():
    """模拟验证码回调"""
    return "123456"

def main():
    print("=" * 60)
    print("自动测试 Cursor 桌面自动化")
    print("=" * 60)
    
    # 使用测试邮箱
    email = "test@example.com"
    
    print(f"使用测试邮箱: {email}")
    print("注意: 这只是测试窗口检测和基本功能，不会真正登录")
    
    # 创建自动化实例
    automation = CursorDesktopAutomation(
        email=email,
        otp_callback=mock_otp_callback,
        log_fn=print
    )
    
    # 测试依赖检查
    print("\n1. 测试依赖检查...")
    deps_ok = automation.ensure_dependencies()
    print(f"   依赖检查: {'✅ 通过' if deps_ok else '❌ 失败'}")
    
    # 测试窗口查找
    print("\n2. 测试窗口查找...")
    hwnd = automation.find_cursor_window()
    if hwnd:
        print(f"   ✅ 找到窗口: {hwnd}")
    else:
        print("   ⚠️ 未找到 Cursor 窗口")
        print("   尝试启动 Cursor...")
        launch_ok = automation.launch_cursor()
        print(f"   启动结果: {'✅ 成功' if launch_ok else '❌ 失败'}")
    
    print("\n3. 测试完成")
    print("=" * 60)
    print("如果看到上述步骤都正常，说明功能已就绪")
    print("现在可以通过 UI 点击 '可视切换到桌面应用' 测试完整流程")
    print("=" * 60)

if __name__ == "__main__":
    main()
