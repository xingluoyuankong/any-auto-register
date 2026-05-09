#!/usr/bin/env python3
"""
绕过Grok的临时邮箱检测
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def bypass_detection():
    """绕过Grok的临时邮箱检测"""
    print("🎯 绕过Grok的临时邮箱检测")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 方法1: 使用不被检测的邮箱服务
    print("🔄 方法1: 测试不同的邮箱服务...")
    
    mailbox_services = [
        "mailtm_api",  # Mail.tm - 可能不被检测
        "tempmail_lol_api",  # tempmail.lol
        "onesecmail_api",  # 1secmail
        "tempmail_org_api",  # tempmail.org
    ]
    
    for service in mailbox_services:
        print(f"\n测试邮箱服务: {service}")
        
        try:
            mailbox = create_mailbox(service, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            # 创建Grok实例
            grok = GrokRegister(
                captcha_solver=captcha_solver,
                yescaptcha_key=None,
                proxy=None,
                log_fn=lambda x: None  # 静默
            )
            
            # 发送OTP
            result = grok.step1_send_otp(email)
            print(f"  ✅ OTP发送成功")
            
            # 等待邮件
            time.sleep(10)
            
            # 检查邮件
            current_ids = mailbox.get_current_ids(email_account)
            print(f"  邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print(f"  ✅ {service} 收到邮件!")
                
                # 尝试获取验证码
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
                    print(f"  ✅ 获取验证码: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print(f"  🎉 {service} + Grok 成功!")
                    
                    return True
                
                except Exception as e:
                    print(f"  ❌ 获取验证码失败: {e}")
            else:
                print(f"  ❌ {service} 没有收到邮件")
        
        except Exception as e:
            print(f"  ❌ {service} 测试失败: {e}")
    
    # 方法2: 修改请求头
    print("\n🔄 方法2: 修改请求头...")
    
    # 检查是否可以修改Grok的请求头
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 检查Grok的session
    if hasattr(grok, 's'):
        print("找到Grok的session")
        print(f"当前headers: {grok.s.headers}")
        
        # 修改User-Agent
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
        })
        
        print(f"修改后headers: {grok.s.headers}")
        
        # 测试修改后的请求
        print("🔄 测试修改后的请求...")
        
        mailbox = create_mailbox("mailtm_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        result = grok.step1_send_otp(email)
        print(f"✅ 修改后OTP发送成功")
        
        time.sleep(10)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ 修改请求头后收到邮件!")
            
            try:
                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
                print(f"✅ 获取验证码: {code}")
                
                step2_result = grok.step2_verify_otp(email, code, result)
                step3_result = grok.step3_signup(step2_result)
                step4_result = grok.step4_set_cookies(step3_result)
                print("🎉 修改请求头后成功!")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
    
    # 方法3: 使用更真实的域名
    print("\n🔄 方法3: 使用更真实的域名...")
    
    # 尝试使用自定义邮箱域名
    realistic_domains = [
        "user@mailboxhub.org",
        "test@tempmail.app", 
        "demo@quickemail.in",
        "sample@easymail.online",
        "admin@fastmail.xyz"
    ]
    
    for email in realistic_domains:
        print(f"\n测试真实域名: {email}")
        
        try:
            result = grok.step1_send_otp(email)
            print(f"✅ 发送成功: {result}")
            
            time.sleep(3)
            
        except Exception as e:
            print(f"❌ 发送失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 绕过Grok的临时邮箱检测")
    print("=" * 80)
    
    success = bypass_detection()
    
    if success:
        print("\n🎉 成功绕过检测并完成注册!")
        return 0
    else:
        print("\n❌ 绕过检测失败")
        print("💡 可能需要:")
        print("  1. 使用真实邮箱")
        print("  2. 找到更隐蔽的临时邮箱服务")
        print("  3. 修改更多请求参数")
        print("  4. 使用不同的注册策略")
        return 1


if __name__ == "__main__":
    sys.exit(main())
