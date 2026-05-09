#!/usr/bin/env python3
"""
直接测试修复后的 Cursor 注册流程
不依赖后端，直接调用注册器
"""
import sys
import os
import time
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from platforms.cursor.browser_register import CursorBrowserRegister

def test_register():
    """直接测试注册流程"""
    print("🧪 直接测试 Cursor 注册流程（CSP 修复版）...")
    
    # 创建注册器
    register = CursorBrowserRegister(
        captcha=None,
        headless=False,  # 显示浏览器便于观察
        proxy=None,
        otp_callback=None,
        phone_callback=None,
        log_fn=print
    )
    
    # 测试邮箱
    test_email = f"test{int(time.time())}@gmail.com"
    test_password = "Test123456!"
    
    print(f"📧 测试邮箱: {test_email}")
    print(f"🔑 测试密码: {test_password}")
    print("⚠️ 请手动获取验证码并输入")
    
    # 手动获取验证码的回调
    def manual_otp():
        otp = input("请输入收到的验证码: ").strip()
        return otp
    
    register.otp_callback = manual_otp
    
    try:
        print("="*50)
        print("开始注册流程（已修复 CSP 问题）...")
        print("="*50)
        
        # 运行注册
        result = register.run(test_email, test_password)
        
        print("\n" + "="*50)
        print("注册结果:")
        print("="*50)
        print(f"邮箱: {result.get('email')}")
        print(f"密码: {'已设置' if result.get('password') else '未设置'}")
        if result.get('password'):
            print(f"密码值: {result.get('password')}")
        print(f"Token: {result.get('token', '无')[:20]}..." if result.get('token') else "无")
        
        if result.get('token'):
            print("✅ 注册成功！CSP 修复有效！")
            return True
        else:
            print("❌ 注册失败！")
            return False
            
    except Exception as e:
        print(f"❌ 注册过程中出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_register()
    if success:
        print("\n🎉 CSP 修复测试成功！")
    else:
        print("\n💥 CSP 修复测试失败！")
