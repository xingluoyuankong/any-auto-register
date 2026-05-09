#!/usr/bin/env python3
"""
彻底搞清楚邮件的真实情况
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def debug_mail_reality():
    """彻底搞清楚邮件的真实情况"""
    print("🔍 彻底搞清楚邮件的真实情况")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试guerrillamail的邮件情况
    print("\n🔄 测试guerrillamail邮件情况...")
    
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"邮箱: {email}")
    print(f"邮箱类型: {type(mailbox)}")
    
    # 检查初始邮件状态
    initial_ids = mailbox.get_current_ids(email_account)
    print(f"初始邮件数: {len(initial_ids)}")
    print(f"初始邮件ID: {initial_ids}")
    
    if initial_ids:
        print("⚠️ 邮箱创建时就有邮件！")
        mail_id = list(initial_ids)[0]
        print(f"邮件ID: {mail_id}")
        
        # 检查邮件内容
        try:
            if hasattr(mailbox, '_fetch_mail_body'):
                content = mailbox._fetch_mail_body(int(mail_id))
                print(f"邮件内容: {content[:200]}...")
                
                # 检查是否是Grok相关邮件
                if 'grok' in content.lower() or 'x.ai' in content.lower():
                    print("⚠️ 这是Grok相关的旧邮件！")
                else:
                    print("这是其他邮件，不是Grok的")
            else:
                print("无法获取邮件内容")
        except Exception as e:
            print(f"获取邮件内容失败: {e}")
    
    # 发送新的OTP
    print("\n🔄 发送新的OTP...")
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    result = grok.step1_send_otp(email)
    print("✅ OTP发送成功")
    
    # 立即检查新邮件
    print("\n🔄 立即检查新邮件...")
    time.sleep(5)
    
    new_ids = mailbox.get_current_ids(email_account)
    print(f"新邮件数: {len(new_ids)}")
    print(f"新邮件ID: {new_ids}")
    
    # 比较邮件ID
    if new_ids != initial_ids:
        print("✅ 有新邮件!")
        new_mail_ids = new_ids - initial_ids
        print(f"新邮件ID: {new_mail_ids}")
        
        if new_mail_ids:
            new_mail_id = list(new_mail_ids)[0]
            print(f"最新邮件ID: {new_mail_id}")
            
            # 检查新邮件内容
            try:
                if hasattr(mailbox, '_fetch_mail_body'):
                    content = mailbox._fetch_mail_body(int(new_mail_id))
                    print(f"新邮件内容: {content[:300]}...")
                    
                    # 查找验证码
                    import re
                    match = re.search(r'\b(\d{6})\b', content)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # 完成注册
                        step2_result = grok.step2_verify_otp(email, code, result)
                        step3_result = grok.step3_signup(step2_result)
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("🎉 Grok注册成功!")
                        return True
                    else:
                        print("❌ 新邮件中没有验证码")
                else:
                    print("无法获取新邮件内容")
            except Exception as e:
                print(f"获取新邮件内容失败: {e}")
    else:
        print("❌ 没有新邮件")
    
    # 测试其他邮箱服务为什么不能获取
    print("\n🔄 测试其他邮箱服务...")
    
    other_services = ["temp_mail_api_new", "maildrop_cc_api"]
    
    for service in other_services:
        print(f"\n测试 {service}:")
        
        try:
            other_mailbox = create_mailbox(service, {})
            other_email_account = other_mailbox.get_email()
            other_email = other_email_account.email
            
            print(f"  邮箱: {other_email}")
            print(f"  类型: {type(other_mailbox)}")
            
            # 检查初始状态
            other_initial_ids = other_mailbox.get_current_ids(other_email_account)
            print(f"  初始邮件数: {len(other_initial_ids)}")
            
            # 发送OTP
            other_result = grok.step1_send_otp(other_email)
            print(f"  OTP发送成功")
            
            # 等待邮件
            time.sleep(5)
            other_new_ids = other_mailbox.get_current_ids(other_email_account)
            print(f"  新邮件数: {len(other_new_ids)}")
            
            if len(other_new_ids) > len(other_initial_ids):
                print(f"  ✅ {service} 收到邮件!")
            else:
                print(f"  ❌ {service} 没有收到邮件")
                
        except Exception as e:
            print(f"  ❌ {service} 测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 彻底搞清楚邮件的真实情况")
    print("=" * 80)
    
    success = debug_mail_reality()
    
    if success:
        print("\n🎉 问题解决!")
        return 0
    else:
        print("\n❌ 需要进一步分析")
        return 1


if __name__ == "__main__":
    sys.exit(main())
