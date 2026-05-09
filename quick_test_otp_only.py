#!/usr/bin/env python3
"""
快速测试OTP步骤，不等待
专注于验证码接收问题
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def quick_test_otp_step():
    """快速测试OTP步骤"""
    print("🎯 快速测试OTP步骤")
    print("=" * 60)
    
    # 测试Grok - 它明确说"验证码已发送"
    try:
        from platforms.grok.core import GrokRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 邮箱: {email}")
        
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # 只测试OTP发送步骤
        print("🔄 Step 1: 发送OTP...")
        result = grok.step1_send_otp(email)
        print(f"✅ OTP发送成功: {result}")
        
        # 立即检查邮件（不等待）
        print("📧 立即检查邮件...")
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ 有邮件!")
            # 查看最新邮件
            latest_mail = current_ids[0]
            content = mailbox.get_mail_content(email_account, latest_mail)
            print(f"主题: {content.get('subject', 'N/A')}")
            print(f"发件人: {content.get('from', 'N/A')}")
            
            # 查找验证码
            import re
            code_match = re.search(r'\b(\d{6})\b', content.get('subject', '') + ' ' + content.get('body', ''))
            if code_match:
                code = code_match.group(1)
                print(f"✅ 找到验证码: {code}")
                
                # 立即验证OTP
                print("🔄 立即验证OTP...")
                step2_result = grok.step2_verify_otp(email, code, result)
                print(f"✅ OTP验证成功: {step2_result}")
                
                return True
            else:
                print("❌ 邮件中没有验证码")
        else:
            print("❌ 没有邮件")
        
    except Exception as e:
        print(f"❌ Grok测试失败: {e}")
    
    # 测试Cursor
    try:
        from platforms.cursor.core import CursorRegister
        
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"\n📧 测试Cursor - 邮箱: {email}")
        
        cursor = CursorRegister(proxy=None, log_fn=print)
        
        print("🔄 Step 1: 获取session...")
        session_data = cursor.step1_get_session()
        
        print("🔄 Step 2: 提交邮箱...")
        result = cursor.step2_submit_email(email, session_data)
        
        # 立即检查邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ Cursor有邮件!")
            return True
        else:
            print("❌ Cursor没有邮件")
        
    except Exception as e:
        print(f"❌ Cursor测试失败: {e}")
    
    return False


def test_different_mailbox_providers():
    """测试不同邮箱提供商"""
    print("\n🔧 测试不同邮箱提供商")
    print("=" * 60)
    
    providers = ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]
    
    for provider in providers:
        print(f"\n🔄 测试 {provider}...")
        
        try:
            mailbox = create_mailbox(provider, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            # 快速测试Grok
            from platforms.grok.core import GrokRegister
            captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
            grok = GrokRegister(
                captcha_solver=captcha_solver,
                yescaptcha_key=None,
                proxy=None,
                log_fn=lambda x: None  # 静默日志
            )
            
            # 发送OTP
            result = grok.step1_send_otp(email)
            
            # 立即检查
            current_ids = mailbox.get_current_ids(email_account)
            
            if len(current_ids) > 0:
                print(f"  ✅ {provider} 立即收到邮件!")
                return provider
            else:
                print(f"  ❌ {provider} 没有邮件")
        
        except Exception as e:
            print(f"  ❌ {provider} 失败: {e}")
    
    return None


def main():
    """主函数"""
    print("🎯 快速OTP测试器")
    print("=" * 80)
    print("📋 不等待，直接测试OTP步骤")
    print("=" * 80)
    
    # 快速测试OTP
    otp_success = quick_test_otp_step()
    
    # 测试不同邮箱提供商
    working_provider = test_different_mailbox_providers()
    
    print(f"\n📊 快速测试结果:")
    print("=" * 80)
    print(f"OTP测试: {'✅ 成功' if otp_success else '❌ 失败'}")
    print(f"可用邮箱: {working_provider if working_provider else '❌ 无'}")
    
    if otp_success or working_provider:
        print("\n🎉 找到了工作的方案!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
