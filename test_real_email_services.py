#!/usr/bin/env python3
"""
测试真实的邮箱服务
检查是否是邮箱服务的问题
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox
from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver


def test_all_mailbox_services():
    """测试所有邮箱服务"""
    print("🔍 测试所有邮箱服务")
    print("=" * 60)
    
    mailbox_providers = [
        "temp_mail_api_new",
        "maildrop_cc_api", 
        "tempmail_api_free_api"
    ]
    
    for provider in mailbox_providers:
        print(f"\n🔄 测试 {provider}...")
        
        try:
            mailbox = create_mailbox(provider, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            # 检查初始状态
            initial_ids = mailbox.get_current_ids(email_account)
            print(f"  初始邮件数: {len(initial_ids)}")
            
            # 尝试手动发送测试邮件（如果支持）
            if hasattr(mailbox, 'send_test_email'):
                try:
                    mailbox.send_test_email(email_account)
                    print(f"  ✅ 发送测试邮件成功")
                except Exception as e:
                    print(f"  ❌ 发送测试邮件失败: {e}")
            
            print(f"  ✅ {provider} 工作正常")
            
        except Exception as e:
            print(f"  ❌ {provider} 失败: {e}")


def test_with_real_email_domain():
    """测试使用真实邮箱域名"""
    print("\n🔍 测试使用真实邮箱域名")
    print("=" * 60)
    
    # 使用更真实的邮箱域名格式
    real_email_domains = [
        "gmail.com",
        "outlook.com", 
        "yahoo.com",
        "hotmail.com"
    ]
    
    # 创建假的但看起来真实的邮箱
    import random
    import string
    
    for domain in real_email_domains:
        username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        fake_email = f"{username}@{domain}"
        
        print(f"\n🔄 测试邮箱: {fake_email}")
        
        # 测试各个平台是否接受这个邮箱
        platforms_to_test = ["cursor", "grok"]
        
        for platform in platforms_to_test:
            try:
                if platform == "cursor":
                    from platforms.cursor.core import CursorRegister
                    register = CursorRegister(proxy=None, log_fn=print)
                    
                    # Step 1
                    session_data = register.step1_get_session()
                    print(f"  {platform} Step 1: ✅")
                    
                    # Step 2
                    result = register.step2_submit_email(fake_email, session_data)
                    if result is None:
                        print(f"  {platform} Step 2: ✅ (接受邮箱)")
                    else:
                        print(f"  {platform} Step 2: ✅ {result}")
                
                elif platform == "grok":
                    from platforms.grok.core import GrokRegister
                    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
                    register = GrokRegister(
                        captcha_solver=captcha_solver,
                        yescaptcha_key=None,
                        proxy=None,
                        log_fn=print
                    )
                    
                    # Step 1
                    result = register.step1_send_otp(fake_email)
                    print(f"  {platform} Step 1: ✅ (验证码已发送)")
                
            except Exception as e:
                print(f"  {platform}: ❌ {e}")


def test_manual_email_verification():
    """手动测试邮件验证"""
    print("\n🔍 手动测试邮件验证")
    print("=" * 60)
    
    try:
        # 使用Grok因为它明确说"验证码已发送"
        from platforms.grok.core import GrokRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用多个邮箱服务测试
        mailbox_providers = ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]
        
        for provider in mailbox_providers:
            print(f"\n🔄 使用 {provider} 测试Grok...")
            
            try:
                mailbox = create_mailbox(provider, {})
                email_account = mailbox.get_email()
                email = email_account.email
                
                print(f"  邮箱: {email}")
                
                grok = GrokRegister(
                    captcha_solver=captcha_solver,
                    yescaptcha_key=None,
                    proxy=None,
                    log_fn=print
                )
                
                # 发送OTP
                result = grok.step1_send_otp(email)
                print(f"  发送OTP: ✅")
                
                # 等待更长时间
                import time
                print(f"  等待邮件...")
                time.sleep(30)
                
                # 检查邮件
                current_ids = mailbox.get_current_ids(email_account)
                print(f"  邮件数: {len(current_ids)}")
                
                if len(current_ids) > 0:
                    print(f"  ✅ {provider} 收到邮件!")
                    
                    # 查看邮件内容
                    for mail_id in current_ids:
                        try:
                            content = mailbox.get_mail_content(email_account, mail_id)
                            print(f"    主题: {content.get('subject', 'N/A')}")
                            print(f"    发件人: {content.get('from', 'N/A')}")
                            print(f"    内容: {content.get('body', '')[:100]}...")
                            
                            # 查找验证码
                            import re
                            code_patterns = [r'\b(\d{6})\b', r'code[:\s]+(\d{6})']
                            
                            for pattern in code_patterns:
                                match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                                if match:
                                    code = match.group(1)
                                    print(f"    ✅ 找到验证码: {code}")
                                    
                                    # 完成注册
                                    step2_result = grok.step2_verify_otp(email, code, result)
                                    print(f"    ✅ 验证OTP成功")
                                    
                                    step3_result = grok.step3_signup(step2_result)
                                    print(f"    ✅ 注册成功")
                                    
                                    step4_result = grok.step4_set_cookies(step3_result)
                                    print(f"    🎉 Grok完全注册成功!")
                                    
                                    return True
                        
                        except Exception as e:
                            print(f"    读取邮件失败: {e}")
                else:
                    print(f"  ❌ {provider} 没有收到邮件")
                
            except Exception as e:
                print(f"  ❌ {provider} 测试失败: {e}")
    
    except Exception as e:
        print(f"❌ 手动测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 测试真实邮箱服务")
    print("=" * 80)
    
    # 测试所有邮箱服务
    test_all_mailbox_services()
    
    # 测试真实邮箱域名
    test_with_real_email_domain()
    
    # 手动测试邮件验证
    success = test_manual_email_verification()
    
    print(f"\n📊 测试结果:")
    print("=" * 80)
    
    if success:
        print("🎉 找到了可以工作的邮箱服务!")
        return 0
    else:
        print("❌ 所有邮箱服务都有问题")
        print("💡 可能需要:")
        print("  1. 使用真实邮箱")
        print("  2. 使用更高级的浏览器模拟")
        print("  3. 检查平台反自动化检测")
        return 1


if __name__ == "__main__":
    sys.exit(main())
