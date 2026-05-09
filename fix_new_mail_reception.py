#!/usr/bin/env python3
"""
修复新邮件接收问题
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fix_new_mail_reception():
    """修复新邮件接收问题"""
    print("🔧 修复新邮件接收问题")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 创建新的guerrillamail邮箱
    print("🔄 创建新的guerrillamail邮箱...")
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"邮箱: {email}")
    
    # 清空旧邮件
    print("🔄 清空旧邮件...")
    initial_ids = mailbox.get_current_ids(email_account)
    print(f"旧邮件数: {len(initial_ids)}")
    
    # 等待一段时间再创建新邮箱
    time.sleep(3)
    
    # 创建另一个新邮箱
    print("🔄 创建另一个新邮箱...")
    mailbox2 = create_mailbox("guerrillamail_api", {})
    email_account2 = mailbox2.get_email()
    email2 = email_account2.email
    
    print(f"新邮箱: {email2}")
    
    # 检查新邮箱的初始状态
    new_initial_ids = mailbox2.get_current_ids(email_account2)
    print(f"新邮箱初始邮件数: {len(new_initial_ids)}")
    
    # 发送OTP到新邮箱
    print("🔄 发送OTP到新邮箱...")
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    result = grok.step1_send_otp(email2)
    print("✅ OTP发送成功")
    
    # 等待更长时间
    print("🔄 等待更长时间...")
    for i in range(12):  # 等待60秒，每5秒检查一次
        time.sleep(5)
        current_ids = mailbox2.get_current_ids(email_account2)
        print(f"等待 { (i+1)*5 }秒后邮件数: {len(current_ids)}")
        
        if len(current_ids) > len(new_initial_ids):
            print("✅ 收到新邮件!")
            
            # 获取新邮件
            new_mail_ids = current_ids - new_initial_ids
            new_mail_id = list(new_mail_ids)[0]
            print(f"新邮件ID: {new_mail_id}")
            
            # 尝试获取邮件内容
            try:
                # 检查邮箱类型
                print(f"邮箱类型: {type(mailbox2)}")
                
                # 尝试不同的方法获取内容
                methods_to_try = [
                    ('_fetch_mail_body', [int(new_mail_id)]),
                    ('_fetch_mail_body', [new_mail_id, email_account2]),
                    ('get_mail_content', [email_account2, new_mail_id]),
                    ('get_mail', [email_account2, new_mail_id]),
                ]
                
                for method_name, args in methods_to_try:
                    if hasattr(mailbox2, method_name):
                        try:
                            method = getattr(mailbox2, method_name)
                            content = method(*args)
                            print(f"✅ {method_name} 成功获取内容")
                            print(f"邮件内容: {content[:300]}...")
                            
                            # 查找验证码
                            import re
                            match = re.search(r'\b(\d{6})\b', content)
                            if match:
                                code = match.group(1)
                                print(f"✅ 找到验证码: {code}")
                                
                                # 完成注册
                                step2_result = grok.step2_verify_otp(email2, code, result)
                                step3_result = grok.step3_signup(step2_result)
                                step4_result = grok.step4_set_cookies(step3_result)
                                print("🎉 Grok注册成功!")
                                return True
                            else:
                                print("❌ 邮件中没有验证码")
                            
                            break
                        except Exception as e:
                            print(f"❌ {method_name} 失败: {e}")
                            continue
                    else:
                        print(f"❌ 没有 {method_name} 方法")
                
                # 如果所有方法都失败，尝试wait_for_code
                print("🔄 尝试wait_for_code...")
                try:
                    code = mailbox2.wait_for_code(email_account2, keyword="grok", timeout=30)
                    print(f"✅ wait_for_code 成功: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email2, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 Grok注册成功!")
                    return True
                    
                except Exception as e:
                    print(f"❌ wait_for_code 失败: {e}")
                
            except Exception as e:
                print(f"❌ 获取邮件内容失败: {e}")
            
            break
    
    print("❌ 60秒后仍然没有收到新邮件")
    
    # 尝试其他邮箱服务
    print("\n🔄 尝试其他邮箱服务...")
    
    other_services = ["temp_mail_api_new", "maildrop_cc_api"]
    
    for service in other_services:
        print(f"\n测试 {service}:")
        
        try:
            # 创建新邮箱
            other_mailbox = create_mailbox(service, {})
            other_email_account = other_mailbox.get_email()
            other_email = other_email_account.email
            
            print(f"  邮箱: {other_email}")
            
            # 发送OTP
            other_result = grok.step1_send_otp(other_email)
            print(f"  OTP发送成功")
            
            # 等待邮件
            for i in range(6):  # 等待30秒
                time.sleep(5)
                other_ids = other_mailbox.get_current_ids(other_email_account)
                if len(other_ids) > 0:
                    print(f"  ✅ {service} 在 { (i+1)*5 }秒后收到邮件!")
                    
                    # 尝试获取验证码
                    try:
                        code = other_mailbox.wait_for_code(other_email_account, keyword="grok", timeout=10)
                        print(f"  ✅ 获取验证码: {code}")
                        
                        # 完成注册
                        step2_result = grok.step2_verify_otp(other_email, code, other_result)
                        step3_result = grok.step3_signup(step2_result)
                        step4_result = grok.step4_set_cookies(step3_result)
                        print(f"  🎉 {service} + Grok 成功!")
                        return True
                        
                    except Exception as e:
                        print(f"  ❌ 获取验证码失败: {e}")
                    
                    break
            
            print(f"  ❌ {service} 30秒后没有收到邮件")
            
        except Exception as e:
            print(f"  ❌ {service} 测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 修复新邮件接收问题")
    print("=" * 80)
    
    success = fix_new_mail_reception()
    
    if success:
        print("\n🎉 邮件接收问题解决!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
