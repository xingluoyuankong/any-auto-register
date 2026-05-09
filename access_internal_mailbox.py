#!/usr/bin/env python3
"""
访问内部邮箱对象
找到真正的GuerrillaMailbox
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def access_internal_mailbox():
    """访问内部邮箱对象"""
    print("🎯 访问内部邮箱对象")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 创建邮箱
    print("🔄 创建邮箱...")
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"邮箱: {email}")
    
    # 找到内部的GuerrillaMailbox
    print("🔄 找到内部的GuerrillaMailbox...")
    
    guerrilla_mailbox = None
    for provider_name, provider_obj in mailbox.providers:
        if 'guerrillamail' in provider_name.lower():
            print(f"找到: {provider_name} -> {type(provider_obj)}")
            guerrilla_mailbox = provider_obj
            break
    
    if not guerrilla_mailbox:
        print("❌ 没有找到GuerrillaMailbox")
        return False
    
    print(f"✅ 找到GuerrillaMailbox: {type(guerrilla_mailbox)}")
    
    # 检查GuerrillaMailbox的方法
    print("🔄 检查GuerrillaMailbox的方法...")
    
    methods = [method for method in dir(guerrilla_mailbox) if not method.startswith('_')]
    print(f"公共方法: {methods}")
    
    private_methods = [method for method in dir(guerrilla_mailbox) if method.startswith('_') and 'mail' in method.lower()]
    print(f"私有邮件方法: {private_methods}")
    
    # 创建Grok实例
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 发送OTP
    print("🔄 发送OTP...")
    result = grok.step1_send_otp(email)
    print("✅ OTP发送成功")
    
    # 等待邮件
    print("🔄 等待邮件...")
    time.sleep(10)
    
    # 使用内部GuerrillaMailbox获取邮件
    print("🔄 使用内部GuerrillaMailbox获取邮件...")
    
    try:
        # 获取邮件ID
        current_ids = guerrilla_mailbox.get_current_ids(email_account)
        print(f"内部邮箱邮件数: {len(current_ids)}")
        
        if current_ids:
            mail_id = list(current_ids)[0]
            print(f"邮件ID: {mail_id}")
            
            # 使用_fetch_mail_body
            if hasattr(guerrilla_mailbox, '_fetch_mail_body'):
                print("✅ 找到_fetch_mail_body方法")
                
                try:
                    content = guerrilla_mailbox._fetch_mail_body(int(mail_id))
                    print(f"✅ 获取邮件内容成功")
                    print(f"邮件内容: {content[:300]}...")
                    
                    # 查找验证码
                    match = re.search(r'\b(\d{6})\b', content)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # 完成注册
                        print("🔄 完成注册...")
                        step2_result = grok.step2_verify_otp(email, code, result)
                        print("✅ OTP验证成功")
                        
                        step3_result = grok.step3_signup(step2_result)
                        print("✅ 注册成功")
                        
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("🎉 Grok注册完全成功!")
                        
                        return True
                    else:
                        print("❌ 邮件中没有验证码")
                
                except Exception as e:
                    print(f"❌ _fetch_mail_body失败: {e}")
            
            # 使用wait_for_code
            if hasattr(guerrilla_mailbox, 'wait_for_code'):
                print("✅ 找到wait_for_code方法")
                
                try:
                    code = guerrilla_mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
                    print(f"✅ wait_for_code成功: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 Grok注册成功!")
                    
                    return True
                
                except Exception as e:
                    print(f"❌ wait_for_code失败: {e}")
        
        else:
            print("❌ 内部邮箱没有邮件")
    
    except Exception as e:
        print(f"❌ 使用内部邮箱失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 访问内部邮箱对象")
    print("=" * 80)
    
    success = access_internal_mailbox()
    
    if success:
        print("\n🎉 成功访问内部邮箱并完成注册!")
        return 0
    else:
        print("\n❌ 访问内部邮箱失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
