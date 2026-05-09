#!/usr/bin/env python3
"""
快速找到对Grok有效的邮箱服务
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def find_working_mailbox_for_grok():
    """找到对Grok有效的邮箱服务"""
    print("🎯 找到对Grok有效的邮箱服务")
    print("=" * 60)
    
    from platforms.grok.core import GrokRegister
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试不同的邮箱服务
    mailbox_providers = [
        "temp_mail_api_new",
        "maildrop_cc_api", 
        "tempmail_api_free_api",
        "guerrillamail_api"
    ]
    
    for provider in mailbox_providers:
        print(f"\n🔄 测试 {provider}...")
        
        try:
            mailbox = create_mailbox(provider, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            grok = GrokRegister(
                captcha_solver=captcha_solver,
                yescaptcha_key=None,
                proxy=None,
                log_fn=lambda x: None  # 静默
            )
            
            # 发送OTP
            result = grok.step1_send_otp(email)
            print(f"  OTP发送: ✅")
            
            # 等待3秒检查邮件
            import time
            time.sleep(3)
            
            current_ids = mailbox.get_current_ids(email_account)
            print(f"  邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print(f"  ✅ {provider} 可以接收Grok邮件!")
                
                # 尝试获取验证码
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=10)
                    print(f"  ✅ 获取验证码: {code}")
                    
                    # 完成注册验证
                    step2_result = grok.step2_verify_otp(email, code, result)
                    print(f"  ✅ OTP验证成功")
                    
                    step3_result = grok.step3_signup(step2_result)
                    print(f"  ✅ 注册成功")
                    
                    step4_result = grok.step4_set_cookies(step3_result)
                    print(f"  🎉 {provider} + Grok 完全成功!")
                    
                    return provider, email, code
                    
                except Exception as e:
                    print(f"  ❌ 获取验证码失败: {e}")
            else:
                print(f"  ❌ {provider} 没有收到邮件")
        
        except Exception as e:
            print(f"  ❌ {provider} 失败: {e}")
    
    return None, None, None


def main():
    """主函数"""
    print("🎯 找到工作的邮箱服务")
    print("=" * 80)
    
    provider, email, code = find_working_mailbox_for_grok()
    
    if provider:
        print(f"\n🎉 找到了!")
        print(f"邮箱服务: {provider}")
        print(f"邮箱: {email}")
        print(f"验证码: {code}")
        return 0
    else:
        print(f"\n❌ 没有找到工作的邮箱服务")
        return 1


if __name__ == "__main__":
    sys.exit(main())
