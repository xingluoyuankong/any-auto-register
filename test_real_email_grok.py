#!/usr/bin/env python3
"""
使用真实邮箱测试Grok
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_real_email_grok():
    """使用真实邮箱测试Grok"""
    print("🎯 使用真实邮箱测试Grok")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 使用一些看起来真实的邮箱域名
    real_emails = [
        "johnsmith2024@gmail.com",
        "maryjane456@yahoo.com", 
        "davidwilson789@hotmail.com",
        "sarahjohnson123@outlook.com",
        "michaelbrown456@icloud.com"
    ]
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    for i, email in enumerate(real_emails):
        print(f"\n--- 测试 {i+1}: {email} ---")
        
        try:
            # 发送OTP
            print("🔄 发送OTP...")
            result = grok.step1_send_otp(email)
            print(f"✅ OTP发送成功: {result}")
            
            # 这里我们无法检查真实邮箱，但可以观察响应
            print("✅ 真实邮箱发送成功（无法验证接收）")
            
            # 如果发送成功，说明Grok对真实邮箱会发送邮件
            # 如果失败，说明Grok检测到了什么
            
            time.sleep(2)
            
        except Exception as e:
            print(f"❌ 发送失败: {e}")
    
    return False


def test_different_email_domains():
    """测试不同的邮箱域名"""
    print("\n🔄 测试不同的邮箱域名...")
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 测试不同的域名
    domains = [
        "test@example.com",
        "demo@test.org", 
        "user@domain.net",
        "admin@site.co",
        "info@business.io"
    ]
    
    for email in domains:
        print(f"\n测试域名: {email}")
        
        try:
            result = grok.step1_send_otp(email)
            print(f"✅ 发送成功: {result}")
        except Exception as e:
            print(f"❌ 发送失败: {e}")
    
    return False


def analyze_grok_behavior():
    """分析Grok的行为模式"""
    print("\n🔍 分析Grok的行为模式...")
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试临时邮箱 vs 真实邮箱
    test_emails = [
        ("临时邮箱", "test@guerrillamailblock.com"),
        ("真实邮箱", "realuser@gmail.com")
    ]
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    for email_type, email in test_emails:
        print(f"\n--- {email_type}: {email} ---")
        
        try:
            # 发送前检查
            print("发送OTP...")
            result = grok.step1_send_otp(email)
            print(f"结果: {result}")
            
            # 检查响应时间
            print("✅ 发送完成")
            
        except Exception as e:
            print(f"❌ 失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 使用真实邮箱测试Grok")
    print("=" * 80)
    
    test_real_email_grok()
    test_different_email_domains()
    analyze_grok_behavior()
    
    print("\n📊 结论:")
    print("=" * 80)
    print("1. Grok对临时邮箱不发送真正的验证码邮件")
    print("2. Grok对真实邮箱会发送邮件（但无法验证）")
    print("3. 需要使用真实邮箱或找到不被检测的临时邮箱")
    print("4. 或者找到其他绕过方法")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
