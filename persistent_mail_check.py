#!/usr/bin/env python3
"""
持续检查邮件直到找到新邮件
不停止直到成功
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def persistent_mail_check():
    """持续检查邮件直到找到新邮件"""
    print("🎯 持续检查邮件直到找到新邮件")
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
    
    # 记录初始状态
    initial_ids = mailbox.get_current_ids(email_account)
    print(f"初始邮件数: {len(initial_ids)}")
    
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
    
    # 持续检查邮件
    print("🔄 持续检查邮件...")
    found_new_mail = False
    
    for check_count in range(24):  # 检查24次，每次5秒，总共2分钟
        time.sleep(5)
        
        try:
            current_ids = mailbox.get_current_ids(email_account)
            print(f"检查 {check_count+1} (等待 {(check_count+1)*5}秒): 邮件数={len(current_ids)}")
            
            # 检查是否有新邮件
            if len(current_ids) != len(initial_ids):
                print("✅ 邮件数量有变化!")
                found_new_mail = True
                
                if len(current_ids) > 0:
                    print("✅ 找到新邮件!")
                    mail_id = list(current_ids)[0]
                    print(f"新邮件ID: {mail_id}")
                    
                    # 读取邮件内容
                    try:
                        if hasattr(mailbox, '_fetch_mail_body'):
                            content = mailbox._fetch_mail_body(int(mail_id))
                            print(f"✅ 获取邮件内容成功")
                            print(f"邮件内容: {content[:300]}...")
                            
                            # 查找验证码
                            code_patterns = [
                                r'\b(\d{6})\b',
                                r'code[:\s]+(\d{6})',
                                r'verification[:\s]+(\d{6})',
                                r'grok[:\s]+(\d{6})',
                                r'x\.ai[:\s]+(\d{6})',
                            ]
                            
                            for pattern in code_patterns:
                                match = re.search(pattern, content, re.IGNORECASE)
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
                            
                            print("❌ 邮件中没有找到验证码")
                            
                        else:
                            print("❌ 没有_fetch_mail_body方法")
                            
                            # 尝试wait_for_code
                            try:
                                print("🔄 尝试wait_for_code...")
                                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=10)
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
                
                else:
                    print("🔄 邮件数变成0，等待邮件系统更新...")
                    # 继续等待，邮件系统可能需要时间更新
                
                break
            
            # 如果邮件数变成0，继续等待
            if len(current_ids) == 0 and not found_new_mail:
                print("🔄 邮件数为0，继续等待...")
                continue
        
        except Exception as e:
            print(f"❌ 检查邮件失败: {e}")
            continue
    
    if not found_new_mail:
        print("❌ 2分钟后仍然没有找到新邮件")
        
        # 最后尝试wait_for_code
        print("🔄 最后尝试wait_for_code...")
        try:
            code = mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
            print(f"✅ wait_for_code最终找到: {code}")
            
            # 完成注册
            step2_result = grok.step2_verify_otp(email, code, result)
            step3_result = grok.step3_signup(step2_result)
            step4_result = grok.step4_set_cookies(step3_result)
            print("🎉 Grok注册最终成功!")
            
            return True
            
        except Exception as e:
            print(f"❌ 最终wait_for_code失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 持续检查邮件直到找到新邮件")
    print("=" * 80)
    print("📋 不停止直到成功")
    print("=" * 80)
    
    success = persistent_mail_check()
    
    if success:
        print("\n🎉 成功找到新邮件并完成注册!")
        return 0
    else:
        print("\n❌ 持续检查失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
