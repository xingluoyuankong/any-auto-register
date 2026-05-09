#!/usr/bin/env python3
"""
读取新邮件的验证码
邮件数从1变成0，说明有新邮件
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def read_new_mail_code():
    """读取新邮件的验证码"""
    print("🎯 读取新邮件的验证码")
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
    
    # 立即检查邮件变化
    print("🔄 检查邮件变化...")
    time.sleep(3)
    
    current_ids = mailbox.get_current_ids(email_account)
    print(f"当前邮件数: {len(current_ids)}")
    
    if len(current_ids) != len(initial_ids):
        print("✅ 邮件数量有变化!")
        
        # 如果邮件数变成0，说明新邮件覆盖了旧邮件
        if len(current_ids) == 0:
            print("🔄 邮件数变成0，新邮件覆盖了旧邮件")
            
            # 等待一下让邮件系统更新
            time.sleep(2)
            
            # 重新获取邮件
            new_ids = mailbox.get_current_ids(email_account)
            print(f"重新获取邮件数: {len(new_ids)}")
            
            if len(new_ids) > 0:
                print("✅ 找到新邮件!")
                mail_id = list(new_ids)[0]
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
            
            else:
                print("❌ 重新获取后仍然没有邮件")
        
        else:
            print(f"🔄 邮件数从 {len(initial_ids)} 变为 {len(current_ids)}")
            
            if len(current_ids) > 0:
                mail_id = list(current_ids)[0]
                print(f"邮件ID: {mail_id}")
                
                # 读取邮件内容
                try:
                    if hasattr(mailbox, '_fetch_mail_body'):
                        content = mailbox._fetch_mail_body(int(mail_id))
                        print(f"邮件内容: {content[:200]}...")
                        
                        # 查找验证码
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
                
                except Exception as e:
                    print(f"❌ 读取失败: {e}")
    
    else:
        print("❌ 邮件数量没有变化")
        
        # 继续等待
        print("🔄 继续等待邮件...")
        for i in range(10):
            time.sleep(5)
            current_ids = mailbox.get_current_ids(email_account)
            print(f"等待 {(i+1)*5}秒: 邮件数={len(current_ids)}")
            
            if len(current_ids) != len(initial_ids):
                print("✅ 邮件有变化!")
                # 这里可以继续处理
                break
    
    return False


def main():
    """主函数"""
    print("🎯 读取新邮件的验证码")
    print("=" * 80)
    
    success = read_new_mail_code()
    
    if success:
        print("\n🎉 成功读取新邮件验证码并完成注册!")
        return 0
    else:
        print("\n❌ 读取新邮件验证码失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
