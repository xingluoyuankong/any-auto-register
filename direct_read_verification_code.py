#!/usr/bin/env python3
"""
直接读取邮箱验证码
不搞复杂的东西，直接读取
"""
import sys
import os
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def direct_read_verification_code():
    """直接读取邮箱验证码"""
    print("🎯 直接读取邮箱验证码")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 创建guerrillamail邮箱
    print("🔄 创建邮箱...")
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"邮箱: {email}")
    
    # 读取现有邮件的验证码
    print("🔄 读取现有邮件验证码...")
    current_ids = mailbox.get_current_ids(email_account)
    print(f"邮件数: {len(current_ids)}")
    
    if current_ids:
        mail_id = list(current_ids)[0]
        print(f"邮件ID: {mail_id}")
        
        # 直接读取邮件内容
        try:
            # 尝试各种方法读取邮件
            content = None
            
            # 方法1: _fetch_mail_body
            if hasattr(mailbox, '_fetch_mail_body'):
                try:
                    content = mailbox._fetch_mail_body(int(mail_id))
                    print("✅ _fetch_mail_body 成功")
                except Exception as e:
                    print(f"❌ _fetch_mail_body 失败: {e}")
            
            # 方法2: wait_for_code
            if not content:
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=5)
                    print(f"✅ wait_for_code 找到: {code}")
                    print(f"这是现有邮件中的验证码: {code}")
                    
                    # 现在发送新的OTP
                    print("\n🔄 发送新的OTP...")
                    grok = GrokRegister(
                        captcha_solver=captcha_solver,
                        yescaptcha_key=None,
                        proxy=None,
                        log_fn=print
                    )
                    
                    result = grok.step1_send_otp(email)
                    print("✅ 新OTP发送成功")
                    
                    # 等待新邮件
                    import time
                    print("🔄 等待新邮件...")
                    
                    for i in range(12):  # 等待60秒
                        time.sleep(5)
                        new_ids = mailbox.get_current_ids(email_account)
                        print(f"等待 {(i+1)*5}秒: 邮件数={len(new_ids)}")
                        
                        # 检查是否有新邮件
                        if new_ids != current_ids:
                            print("✅ 有新邮件!")
                            
                            # 获取新邮件验证码
                            try:
                                new_code = mailbox.wait_for_code(email_account, keyword="grok", timeout=10)
                                print(f"✅ 新验证码: {new_code}")
                                
                                if new_code != code:
                                    print("✅ 确认是新验证码!")
                                    
                                    # 完成注册
                                    step2_result = grok.step2_verify_otp(email, new_code, result)
                                    print("✅ OTP验证成功")
                                    
                                    step3_result = grok.step3_signup(step2_result)
                                    print("✅ 注册成功")
                                    
                                    step4_result = grok.step4_set_cookies(step3_result)
                                    print("🎉 Grok注册完全成功!")
                                    
                                    return True
                                else:
                                    print("❌ 验证码相同，可能是旧邮件")
                                
                            except Exception as e:
                                print(f"❌ 获取新验证码失败: {e}")
                            
                            break
                    
                    print("❌ 60秒内没有新邮件")
                    
                except Exception as e:
                    print(f"❌ wait_for_code 失败: {e}")
            
            # 如果有内容，查找验证码
            if content:
                print(f"邮件内容: {content[:300]}...")
                
                # 查找验证码
                code_patterns = [
                    r'\b(\d{6})\b',
                    r'code[:\s]+(\d{6})',
                    r'verification[:\s]+(\d{6})',
                    r'grok[:\s]+(\d{6})',
                    r'x\.ai[:\s]+(\d{6})',
                ]
                
                found_codes = []
                for pattern in code_patterns:
                    matches = re.findall(pattern, content, re.IGNORECASE)
                    found_codes.extend(matches)
                
                if found_codes:
                    print(f"找到验证码: {found_codes}")
                    
                    # 检查是否是Grok相关邮件
                    if 'grok' in content.lower() or 'x.ai' in content.lower():
                        print("✅ 这是Grok相关邮件")
                    else:
                        print("❌ 这不是Grok邮件")
                        print(f"邮件内容关键词: {[word for word in ['grok', 'x.ai', 'verification', 'code'] if word in content.lower()]}")
                else:
                    print("❌ 邮件中没有验证码")
            
        except Exception as e:
            print(f"❌ 读取邮件失败: {e}")
    else:
        print("❌ 没有邮件")
    
    return False


def main():
    """主函数"""
    print("🎯 直接读取邮箱验证码")
    print("=" * 80)
    print("📋 不搞复杂的东西，直接读取")
    print("=" * 80)
    
    success = direct_read_verification_code()
    
    if success:
        print("\n🎉 成功读取验证码并完成注册!")
        return 0
    else:
        print("\n❌ 读取验证码失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
