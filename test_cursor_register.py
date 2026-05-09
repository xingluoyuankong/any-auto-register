#!/usr/bin/env python3
"""
直接测试 Cursor 注册流程
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from platforms.cursor.browser_register import CursorBrowserRegister

def test_register():
    """测试注册流程"""
    print("🧪 开始测试 Cursor 注册流程...")
    
    # 创建注册器
    register = CursorBrowserRegister(
        captcha=None,
        headless=False,
        proxy=None,
        otp_callback=None,
        phone_callback=None,
        log_fn=print
    )
    
    # 测试邮箱（使用临时邮箱服务）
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
        # 运行注册
        result = register.run(test_email, test_password)
        
        print("\n" + "="*50)
        print("注册结果:")
        print("="*50)
        print(f"邮箱: {result.get('email')}")
        print(f"密码: {'已设置' if result.get('password') else '未设置'}")
        print(f"Token: {result.get('token', '无')[:20]}..." if result.get('token') else "无")
        
        if result.get('token'):
            print("✅ 注册成功！")
        else:
            print("❌ 注册失败！")
            
    except Exception as e:
        print(f"❌ 注册过程中出错: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    import time
    test_register()
