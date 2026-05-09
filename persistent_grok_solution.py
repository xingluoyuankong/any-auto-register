#!/usr/bin/env python3
"""
持续解决Grok注册问题
不停止直到完全成功
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def remove_proxy_settings():
    """移除代理设置"""
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']
    for var in proxy_vars:
        os.environ.pop(var, None)


def test_multiple_mailbox_services():
    """测试多个邮箱服务直到找到工作的"""
    print("🔄 测试多个邮箱服务...")
    
    # 邮箱服务列表
    mailbox_services = [
        "guerrillamail_api",
        "temp_mail_api_new", 
        "maildrop_cc_api",
        "tempmail_api_free_api"
    ]
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    for service in mailbox_services:
        print(f"\n🔄 测试邮箱服务: {service}")
        
        try:
            # 创建邮箱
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
            
            # 等待邮件 - 增加时间
            print(f"  🔄 等待邮件...")
            time.sleep(10)  # 等待10秒
            
            # 检查邮件
            current_ids = mailbox.get_current_ids(email_account)
            print(f"  邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print(f"  ✅ {service} 收到邮件!")
                
                # 尝试获取验证码
                try:
                    # 使用wait_for_code，增加超时时间
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=60)
                    print(f"  ✅ 获取验证码: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    
                    print(f"  🎉 {service} + Grok 完全成功!")
                    return service, email, code, step4_result
                    
                except Exception as e:
                    print(f"  ❌ 获取验证码失败: {e}")
                    
                    # 尝试手动提取
                    try:
                        mail_id = list(current_ids)[0]
                        if hasattr(mailbox, '_fetch_mail_body'):
                            mail_content = mailbox._fetch_mail_body(int(mail_id))
                            print(f"  邮件内容: {mail_content[:100]}...")
                            
                            import re
                            match = re.search(r'\b(\d{6})\b', mail_content)
                            if match:
                                code = match.group(1)
                                print(f"  ✅ 手动提取验证码: {code}")
                                
                                # 完成注册
                                step2_result = grok.step2_verify_otp(email, code, result)
                                step3_result = grok.step3_signup(step2_result)
                                step4_result = grok.step4_set_cookies(step3_result)
                                
                                print(f"  🎉 {service} + Grok 手动提取成功!")
                                return service, email, code, step4_result
                    except Exception as e2:
                        print(f"  ❌ 手动提取也失败: {e2}")
            else:
                print(f"  ❌ {service} 没有收到邮件")
        
        except Exception as e:
            print(f"  ❌ {service} 测试失败: {e}")
            continue
    
    return None, None, None, None


def retry_until_success(max_attempts=5):
    """重试直到成功"""
    print(f"🔄 重试机制 - 最多尝试 {max_attempts} 次")
    
    for attempt in range(1, max_attempts + 1):
        print(f"\n🔄 第 {attempt} 次尝试...")
        
        # 移除代理
        remove_proxy_settings()
        
        # 测试多个邮箱服务
        service, email, code, result = test_multiple_mailbox_services()
        
        if service:
            print(f"\n🎉 第 {attempt} 次尝试成功!")
            return service, email, code, result
        else:
            print(f"❌ 第 {attempt} 次尝试失败")
            if attempt < max_attempts:
                print(f"🔄 等待 30 秒后重试...")
                time.sleep(30)
    
    return None, None, None, None


def main():
    """主函数"""
    print("🎯 持续解决Grok注册问题")
    print("=" * 80)
    print("📋 不停止直到完全成功")
    print("=" * 80)
    
    # 持续重试直到成功
    service, email, code, result = retry_until_success(max_attempts=10)
    
    if service:
        print(f"\n🎉 最终成功!")
        print(f"邮箱服务: {service}")
        print(f"邮箱: {email}")
        print(f"验证码: {code}")
        print(f"注册结果: {result}")
        return 0
    else:
        print(f"\n❌ 所有尝试都失败")
        print("💡 可能需要:")
        print("  1. 使用真实邮箱")
        print("  2. 检查网络环境")
        print("  3. 联系平台支持")
        return 1


if __name__ == "__main__":
    sys.exit(main())
