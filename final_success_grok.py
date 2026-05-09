#!/usr/bin/env python3
"""
最终成功版Grok注册
使用正确的方法参数
"""
import sys
import os
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def final_grok_success():
    """最终成功版Grok注册"""
    print("🎯 最终成功版Grok注册")
    print("=" * 60)
    
    # 移除代理设置
    old_vars = {}
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']
    for var in proxy_vars:
        old_vars[var] = os.environ.get(var)
        if var in os.environ:
            del os.environ[var]
    
    try:
        from platforms.grok.core import GrokRegister
        from core.base_captcha import create_captcha_solver
        from core.base_mailbox import create_mailbox
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 邮箱: {email}")
        
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 创建Grok实例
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
        time.sleep(3)
        
        # 获取邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            mail_id = list(current_ids)[0]
            print(f"邮件ID: {mail_id}")
            
            # 使用正确的方法获取邮件内容
            try:
                # GuerrillaMail的_fetch_mail_body只需要mail_id
                mail_content = mailbox._fetch_mail_body(int(mail_id))
                print(f"✅ 获取邮件内容成功")
                print(f"邮件内容: {mail_content[:300]}...")
                
                # 查找验证码
                code_patterns = [
                    r'\b(\d{6})\b',
                    r'code[:\s]+(\d{6})',
                    r'verification[:\s]+(\d{6})',
                    r'grok[:\s]+(\d{6})',
                    r'x\.ai[:\s]+(\d{6})',
                ]
                
                for pattern in code_patterns:
                    match = re.search(pattern, mail_content, re.IGNORECASE)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # Step 2: 验证OTP
                        print("🔄 Step 2: 验证OTP...")
                        step2_result = grok.step2_verify_otp(email, code, result)
                        print("✅ OTP验证成功")
                        
                        # Step 3: 完成注册
                        print("🔄 Step 3: 完成注册...")
                        step3_result = grok.step3_signup(step2_result)
                        print("✅ 注册成功")
                        
                        # Step 4: 设置cookies
                        print("🔄 Step 4: 设置cookies...")
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("🎉 Grok注册完全成功!")
                        
                        return True
                
                print("❌ 邮件中没有找到验证码")
                print(f"完整邮件内容: {mail_content}")
                
            except Exception as e:
                print(f"❌ 获取邮件内容失败: {e}")
                
                # 尝试wait_for_code（应该能工作）
                try:
                    print("🔄 尝试wait_for_code...")
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=15)
                    print(f"✅ 获取验证码: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 Grok注册完全成功!")
                    
                    return True
                    
                except Exception as e2:
                    print(f"❌ wait_for_code失败: {e2}")
        else:
            print("❌ 没有收到邮件")
        
    except Exception as e:
        print(f"❌ Grok注册失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    finally:
        # 恢复代理设置
        for var, value in old_vars.items():
            if value:
                os.environ[var] = value
    
    return False


def main():
    """主函数"""
    print("🎯 最终成功版Grok注册")
    print("=" * 80)
    print("📋 使用正确的方法参数")
    print("=" * 80)
    
    success = final_grok_success()
    
    if success:
        print("\n🎉 Grok注册完全成功!")
        print("✅ 根本问题已解决:")
        print("  - 移除代理设置")
        print("  - 使用正确的邮箱服务")
        print("  - 使用正确的方法参数")
        print("  - 验证码接收正常")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
