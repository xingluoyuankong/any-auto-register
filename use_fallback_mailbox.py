#!/usr/bin/env python3
"""
使用FallbackMailbox的wait_for_code方法
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def use_fallback_mailbox():
    """使用FallbackMailbox的wait_for_code方法"""
    print("🎯 使用FallbackMailbox的wait_for_code方法")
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
        
        # 使用guerrillamail_api（会返回FallbackMailbox）
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        print(f"邮箱类型: {type(mailbox)}")
        
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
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
        
        # 使用wait_for_code获取验证码
        print("🔄 Step 2: 等待验证码...")
        try:
            # 使用FallbackMailbox的wait_for_code方法
            code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
            print(f"✅ 获取验证码: {code}")
            
            # Step 3: 验证OTP
            print("🔄 Step 3: 验证OTP...")
            step2_result = grok.step2_verify_otp(email, code, result)
            print("✅ OTP验证成功")
            
            # Step 4: 完成注册
            print("🔄 Step 4: 完成注册...")
            step3_result = grok.step3_signup(step2_result)
            print("✅ 注册成功")
            
            # Step 5: 设置cookies
            print("🔄 Step 5: 设置cookies...")
            step4_result = grok.step4_set_cookies(step3_result)
            print("🎉 Grok注册完全成功!")
            
            return True
            
        except Exception as e:
            print(f"❌ wait_for_code失败: {e}")
            
            # 手动检查邮件
            print("🔄 手动检查邮件...")
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 有邮件，但wait_for_code有问题")
                # 这里可能需要手动解析邮件
            else:
                print("❌ 确实没有邮件")
        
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
    print("🎯 使用FallbackMailbox的wait_for_code方法")
    print("=" * 80)
    
    success = use_fallback_mailbox()
    
    if success:
        print("\n🎉 Grok注册成功!")
        print("✅ 使用FallbackMailbox的wait_for_code方法")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
