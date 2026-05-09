#!/usr/bin/env python3
"""
最终Grok测试 - 使用正确的方法获取邮件内容
"""
import sys
import os
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def final_grok_test():
    """最终Grok测试"""
    print("🎯 最终Grok测试")
    print("=" * 60)
    
    try:
        from platforms.grok.core import GrokRegister
        
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 邮箱: {email}")
        
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # Step 1: 发送OTP
        print("🔄 Step 1: 发送OTP...")
        result = grok.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        # 等待邮件
        import time
        time.sleep(5)
        
        # 获取邮件ID
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            mail_id = list(current_ids)[0]
            print(f"邮件ID: {mail_id}")
            
            # 使用_fetch_mail_body方法获取内容
            try:
                mail_body = mailbox._fetch_mail_body(mail_id, email_account)
                print(f"✅ 获取邮件内容成功")
                print(f"邮件内容: {mail_body[:300]}...")
                
                # 查找验证码
                code_patterns = [
                    r'\b(\d{6})\b',
                    r'code[:\s]+(\d{6})',
                    r'verification[:\s]+(\d{6})',
                    r'grok[:\s]+(\d{6})',
                    r'x\.ai[:\s]+(\d{6})',
                ]
                
                for pattern in code_patterns:
                    match = re.search(pattern, mail_body, re.IGNORECASE)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # 完成注册
                        print("🔄 Step 2: 验证OTP...")
                        step2_result = grok.step2_verify_otp(email, code, result)
                        print("✅ OTP验证成功")
                        
                        print("🔄 Step 3: 完成注册...")
                        step3_result = grok.step3_signup(step2_result)
                        print("✅ 注册成功")
                        
                        print("🔄 Step 4: 设置cookies...")
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("🎉 Grok注册完全成功!")
                        
                        return True
                
                print("❌ 邮件中没有找到验证码")
                
            except Exception as e:
                print(f"❌ 获取邮件内容失败: {e}")
        else:
            print("❌ 没有邮件")
        
    except Exception as e:
        print(f"❌ Grok测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 最终Grok测试")
    print("=" * 80)
    
    success = final_grok_test()
    
    if success:
        print("\n🎉 Grok注册成功!")
        print("✅ 找到了正确的方法")
        print("✅ guerrillamail + _fetch_mail_body = 成功")
        return 0
    else:
        print("\n❌ Grok注册失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
