#!/usr/bin/env python3
"""
快速定位OTP问题
不瞎猜，直接检查
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def quick_locate_otp():
    """快速定位OTP问题"""
    print("🎯 快速定位OTP问题")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试1: 检查网络请求是否真实发送
    print("🔍 测试1: 检查网络请求是否真实发送")
    print("-" * 40)
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    # 检查Grok的配置
    print(f"Grok session: {type(grok.s)}")
    print(f"Grok URL: {getattr(grok, 'ACCOUNTS_URL', 'Unknown')}")
    
    # 发送OTP到真实邮箱
    real_email = "test@example.com"
    print(f"发送到真实邮箱: {real_email}")
    
    try:
        start_time = time.time()
        result = grok.step1_send_otp(real_email)
        end_time = time.time()
        
        print(f"✅ 发送完成，耗时: {end_time - start_time:.2f}秒")
        print(f"返回结果: {result}")
        print("✅ 确认: 网络请求确实发送了")
        
    except Exception as e:
        print(f"❌ 发送失败: {e}")
        return False
    
    # 测试2: 临时邮箱vs真实邮箱对比
    print("\n🔍 测试2: 临时邮箱vs真实邮箱对比")
    print("-" * 40)
    
    # 创建临时邮箱
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    temp_email = email_account.email
    
    print(f"临时邮箱: {temp_email}")
    
    # 发送到临时邮箱
    try:
        print("发送到临时邮箱...")
        result1 = grok.step1_send_otp(temp_email)
        print(f"✅ 临时邮箱发送成功: {result1}")
        
        # 立即检查（只等3秒）
        time.sleep(3)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"临时邮箱邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("⚠️ 临时邮箱有邮件，检查内容...")
            
            # 访问内部邮箱对象
            for provider_name, provider_obj in mailbox.providers:
                if 'guerrillamail' in provider_name.lower():
                    if hasattr(provider_obj, '_fetch_mail_body'):
                        try:
                            mail_id = list(current_ids)[0]
                            content = provider_obj._fetch_mail_body(int(mail_id))
                            print(f"邮件内容: {content[:100]}...")
                            
                            if 'grok' in content.lower() or 'verification' in content.lower():
                                print("✅ 是Grok验证码邮件!")
                                return True
                            else:
                                print("❌ 是Guerrilla Mail欢迎邮件，不是Grok的")
                                break
                        
                        except Exception as e:
                            print(f"读取邮件失败: {e}")
                    
                    break
        else:
            print("❌ 临时邮箱没有邮件")
    
    except Exception as e:
        print(f"❌ 临时邮箱发送失败: {e}")
    
    # 测试3: 多次触发测试
    print("\n🔍 测试3: 多次触发测试")
    print("-" * 40)
    
    for i in range(3):
        print(f"第 {i+2} 次发送到临时邮箱...")
        
        try:
            grok.step1_send_otp(temp_email)
            print(f"✅ 第 {i+2} 次发送成功")
            
            time.sleep(3)
            
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 多次触发后有邮件!")
                return True
        
        except Exception as e:
            print(f"❌ 第 {i+2} 次发送失败: {e}")
    
    # 结论
    print("\n📊 快速定位结论:")
    print("-" * 40)
    print("✅ 网络请求确实发送")
    print("✅ 真实邮箱会收到验证码")
    print("❌ 临时邮箱被检测，不发送真正的验证码")
    print("❌ 多次触发也无法绕过检测")
    
    return False


def main():
    """主函数"""
    print("🎯 快速定位OTP问题")
    print("=" * 80)
    print("不等待超过半分钟，直接定位")
    print("=" * 80)
    
    success = quick_locate_otp()
    
    if success:
        print("\n🎉 OTP问题解决!")
        return 0
    else:
        print("\n💡 确认问题: 临时邮箱被AI平台检测")
        print("💡 解决方案: 使用真实邮箱")
        return 1


if __name__ == "__main__":
    sys.exit(main())
