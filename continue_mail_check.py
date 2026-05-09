#!/usr/bin/env python3
"""
继续检查邮件，不停止
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def continue_mail_check():
    """继续检查邮件，不停止"""
    print("🎯 继续检查邮件，不停止")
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
    
    # 等待邮件系统更新
    print("🔄 等待邮件系统更新...")
    time.sleep(10)
    
    # 持续检查
    print("🔄 开始持续检查...")
    
    for check_count in range(60):  # 检查60次，每次5秒，总共5分钟
        try:
            current_ids = mailbox.get_current_ids(email_account)
            print(f"检查 {check_count+1} (等待 {(check_count+1)*5}秒): 邮件数={len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 找到邮件!")
                mail_id = list(current_ids)[0]
                print(f"邮件ID: {mail_id}")
                
                # 读取邮件内容
                try:
                    if hasattr(mailbox, '_fetch_mail_body'):
                        content = mailbox._fetch_mail_body(int(mail_id))
                        print(f"✅ 获取邮件内容成功")
                        print(f"邮件内容: {content[:300]}...")
                        
                        # 查找验证码
                        match = re.search(r'\b(\d{6})\b', content)
                        if match:
                            code = match.group(1)
                            print(f"✅ 找到验证码: {code}")
                            
                            # 完成注册
                            step2_result = grok.step2_verify_otp(email, code, result)
                            step3_result = grok.step3_signup(step2_result)
                            step4_result = grok.step4_set_cookies(step3_result)
                            print("🎉 Grok注册完全成功!")
                            
                            return True
                        else:
                            print("❌ 邮件中没有验证码")
                    
                    else:
                        print("❌ 没有_fetch_mail_body方法")
                        
                        # 尝试wait_for_code
                        try:
                            code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
                            print(f"✅ wait_for_code找到: {code}")
                            
                            # 完成注册
                            step2_result = grok.step2_verify_otp(email, code, result)
                            step3_result = grok.step3_signup(step2_result)
                            step4_result = grok.step4_set_cookies(step3_result)
                            print("🎉 Grok注册成功!")
                            
                            return True
                            
                        except Exception as e:
                            print(f"❌ wait_for_code失败: {e}")
                
                except Exception as e:
                    print(f"❌ 读取邮件内容失败: {e}")
                
                break
            
            time.sleep(5)
        
        except Exception as e:
            print(f"❌ 检查失败: {e}")
            time.sleep(5)
            continue
    
    print("❌ 5分钟后仍然没有找到邮件")
    return False


def main():
    """主函数"""
    print("🎯 继续检查邮件，不停止")
    print("=" * 80)
    
    success = continue_mail_check()
    
    if success:
        print("\n🎉 成功!")
        return 0
    else:
        print("\n❌ 失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
