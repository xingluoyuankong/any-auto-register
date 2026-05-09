#!/usr/bin/env python3
"""
手动提取验证码完成Grok注册
"""
import sys
import os
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def manual_extract_grok_code():
    """手动提取Grok验证码"""
    print("🎯 手动提取Grok验证码")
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
            
            # 尝试不同方法获取邮件内容
            content = None
            
            # 方法1: get_mail_content
            try:
                content = mailbox.get_mail_content(email_account, mail_id)
                print("✅ get_mail_content 成功")
            except:
                pass
            
            # 方法2: get_mail
            if not content:
                try:
                    content = mailbox.get_mail(email_account, mail_id)
                    print("✅ get_mail 成功")
                except:
                    pass
            
            # 方法3: 直接访问邮箱账户
            if not content:
                try:
                    content = email_account.get_mail_content(mail_id)
                    print("✅ email_account.get_mail_content 成功")
                except:
                    pass
            
            if content:
                print(f"邮件内容类型: {type(content)}")
                
                if hasattr(content, 'get'):
                    subject = content.get('subject', '')
                    body = content.get('body', '')
                    from_addr = content.get('from', '')
                    
                    print(f"主题: {subject}")
                    print(f"发件人: {from_addr}")
                    print(f"内容: {body[:200]}...")
                    
                    # 查找验证码
                    code_patterns = [
                        r'\b(\d{6})\b',
                        r'code[:\s]+(\d{6})',
                        r'verification[:\s]+(\d{6})',
                        r'grok[:\s]+(\d{6})',
                        r'x\.ai[:\s]+(\d{6})',
                    ]
                    
                    full_text = subject + ' ' + body
                    
                    for pattern in code_patterns:
                        match = re.search(pattern, full_text, re.IGNORECASE)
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
                
                else:
                    print(f"邮件内容: {str(content)[:500]}...")
                    
                    # 如果是字符串，直接查找验证码
                    if isinstance(content, str):
                        for pattern in code_patterns:
                            match = re.search(pattern, content, re.IGNORECASE)
                            if match:
                                code = match.group(1)
                                print(f"✅ 找到验证码: {code}")
                                return True
            else:
                print("❌ 无法获取邮件内容")
                
                # 检查邮箱账户的方法
                print(f"邮箱账户方法: {[m for m in dir(email_account) if not m.startswith('_')]}")
        else:
            print("❌ 没有邮件")
        
    except Exception as e:
        print(f"❌ 失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 手动提取验证码")
    print("=" * 80)
    
    success = manual_extract_grok_code()
    
    if success:
        print("\n🎉 成功提取验证码并完成注册!")
        return 0
    else:
        print("\n❌ 提取验证码失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
