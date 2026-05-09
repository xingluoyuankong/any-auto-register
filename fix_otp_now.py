#!/usr/bin/env python3
"""
立即修复OTP发送和接收问题
找到不被检测的邮箱服务
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fix_otp_now():
    """立即修复OTP发送和接收问题"""
    print("🎯 立即修复OTP发送和接收问题")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试可能不被检测的邮箱服务
    print("🔄 测试可能不被检测的邮箱服务...")
    
    # 方法1: 使用mailtm_api的不同域名
    print("\n--- 方法1: mailtm_api ---")
    try:
        mailbox = create_mailbox("mailtm_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        result = grok.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        # 等待邮件
        time.sleep(15)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ mailtm_api收到邮件!")
            
            try:
                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
                print(f"✅ 获取验证码: {code}")
                
                # 完成注册
                step2_result = grok.step2_verify_otp(email, code, result)
                step3_result = grok.step3_signup(step2_result)
                step4_result = grok.step4_set_cookies(step3_result)
                print("🎉 mailtm_api + Grok 成功!")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
        else:
            print("❌ mailtm_api没有收到邮件")
    
    except Exception as e:
        print(f"❌ mailtm_api失败: {e}")
    
    # 方法2: 使用onesecmail_api
    print("\n--- 方法2: onesecmail_api ---")
    try:
        mailbox = create_mailbox("onesecmail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        result = grok.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        time.sleep(15)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ onesecmail_api收到邮件!")
            
            try:
                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
                print(f"✅ 获取验证码: {code}")
                
                step2_result = grok.step2_verify_otp(email, code, result)
                step3_result = grok.step3_signup(step2_result)
                step4_result = grok.step4_set_cookies(step3_result)
                print("🎉 onesecmail_api + Grok 成功!")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
        else:
            print("❌ onesecmail_api没有收到邮件")
    
    except Exception as e:
        print(f"❌ onesecmail_api失败: {e}")
    
    # 方法3: 使用自定义邮箱域名
    print("\n--- 方法3: 自定义邮箱域名 ---")
    
    # 尝试使用更真实的域名
    custom_emails = [
        "user@mailboxhub.org",
        "test@tempmail.app",
        "demo@quickemail.in",
        "sample@easymail.online"
    ]
    
    for email in custom_emails:
        print(f"\n测试自定义邮箱: {email}")
        
        try:
            result = grok.step1_send_otp(email)
            print("✅ OTP发送成功")
            
            # 这里我们无法检查自定义邮箱，但可以观察响应
            print("✅ 自定义邮箱发送成功")
            
            time.sleep(2)
            
        except Exception as e:
            print(f"❌ 自定义邮箱失败: {e}")
    
    # 方法4: 修改Grok的请求头
    print("\n--- 方法4: 修改Grok的请求头 ---")
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 修改请求头使其更像真实浏览器
    if hasattr(grok, 's'):
        grok.s.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'application/grpc-web+proto',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Origin': 'https://accounts.x.ai',
            'Referer': 'https://accounts.x.ai/sign-up',
            'Sec-Fetch-Dest': 'empty',
            'Sec-Fetch-Mode': 'cors',
            'Sec-Fetch-Site': 'same-origin',
            'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
        })
        
        print("✅ 请求头已修改")
        
        # 测试修改后的效果
        try:
            mailbox = create_mailbox("mailtm_api", {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"测试邮箱: {email}")
            
            result = grok.step1_send_otp(email)
            print("✅ 修改后OTP发送成功")
            
            time.sleep(15)
            
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 修改请求头后收到邮件!")
                
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
                    print(f"✅ 获取验证码: {code}")
                    
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 修改请求头后成功!")
                    
                    return True
                
                except Exception as e:
                    print(f"❌ 获取验证码失败: {e}")
            else:
                print("❌ 修改请求头后仍然没有邮件")
        
        except Exception as e:
            print(f"❌ 修改请求头测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 立即修复OTP发送和接收问题")
    print("=" * 80)
    
    success = fix_otp_now()
    
    if success:
        print("\n🎉 OTP问题已修复!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        print("💡 问题确认: 临时邮箱被AI平台检测")
        print("💡 解决方案: 使用真实邮箱或找到不被检测的服务")
        return 1


if __name__ == "__main__":
    sys.exit(main())
