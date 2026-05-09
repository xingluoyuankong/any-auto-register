#!/usr/bin/env python3
"""
立即修复OTP问题
使用真实邮箱或找到不被检测的邮箱
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def immediate_fix():
    """立即修复OTP问题"""
    print("🎯 立即修复OTP问题")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 方案1: 使用真实邮箱（立即可用）
    print("🚀 方案1: 使用真实邮箱")
    print("-" * 30)
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    print("请输入您的真实邮箱:")
    real_email = input("邮箱: ").strip()
    
    if "@" in real_email and "." in real_email:
        try:
            print(f"🔄 发送验证码到: {real_email}")
            result = grok.step1_send_otp(real_email)
            print("✅ 验证码已发送!")
            
            print("📧 请检查您的邮箱（包括垃圾邮件文件夹）")
            code = input("请输入6位验证码: ").strip()
            
            if len(code) == 6 and code.isdigit():
                print("🔄 验证验证码...")
                step2_result = grok.step2_verify_otp(real_email, code, result)
                print("✅ 验证成功!")
                
                print("🔄 完成注册...")
                step3_result = grok.step3_signup(step2_result)
                print("✅ 注册成功!")
                
                print("🔄 设置cookies...")
                step4_result = grok.step4_set_cookies(step3_result)
                print("🎉 Grok注册完全成功!")
                
                return True
            else:
                print("❌ 验证码格式错误")
        
        except Exception as e:
            print(f"❌ 注册失败: {e}")
    else:
        print("❌ 邮箱格式错误")
    
    # 方案2: 尝试其他邮箱服务
    print("\n🚀 方案2: 尝试其他邮箱服务")
    print("-" * 30)
    
    from core.base_mailbox import create_mailbox
    
    # 尝试其他可能不被检测的服务
    other_services = [
        "catchmail_io_api",
        "nada_email_api", 
        "tempmail_so_api"
    ]
    
    for service in other_services:
        print(f"\n尝试 {service}:")
        
        try:
            mailbox = create_mailbox(service, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            # 发送OTP
            result = grok.step1_send_otp(email)
            print("  ✅ 发送成功")
            
            # 立即检查
            import time
            time.sleep(5)
            
            current_ids = mailbox.get_current_ids(email_account)
            print(f"  邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print(f"  ✅ {service} 收到邮件!")
                
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=10)
                    print(f"  ✅ 验证码: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print(f"  🎉 {service} 注册成功!")
                    
                    return True
                
                except Exception as e:
                    print(f"  ❌ 获取验证码失败: {e}")
            else:
                print(f"  ❌ {service} 没有收到邮件")
        
        except Exception as e:
            print(f"  ❌ {service} 失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 立即修复OTP问题")
    print("=" * 80)
    print("基于快速定位结果的解决方案")
    print("=" * 80)
    
    success = immediate_fix()
    
    if success:
        print("\n🎉 OTP问题已修复!")
        return 0
    else:
        print("\n💡 建议: 使用真实邮箱是最可靠的解决方案")
        return 1


if __name__ == "__main__":
    sys.exit(main())
