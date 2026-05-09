#!/usr/bin/env python3
"""
使用wait_for_code但增加等待时间
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def use_wait_for_code_long():
    """使用wait_for_code但增加等待时间"""
    print("🎯 使用wait_for_code但增加等待时间")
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
    
    # 等待一段时间让邮件系统更新
    print("🔄 等待邮件系统更新...")
    time.sleep(15)
    
    # 使用wait_for_code，增加超时时间
    print("🔄 使用wait_for_code（超时120秒）...")
    
    try:
        code = mailbox.wait_for_code(email_account, keyword="grok", timeout=120)
        print(f"✅ wait_for_code成功: {code}")
        
        # 完成注册
        print("🔄 完成注册...")
        step2_result = grok.step2_verify_otp(email, code, result)
        print("✅ OTP验证成功")
        
        step3_result = grok.step3_signup(step2_result)
        print("✅ 注册成功")
        
        step4_result = grok.step4_set_cookies(step3_result)
        print("🎉 Grok注册完全成功!")
        
        return True
        
    except Exception as e:
        print(f"❌ wait_for_code失败: {e}")
        
        # 手动检查邮件
        print("🔄 手动检查邮件...")
        
        for i in range(12):  # 再检查12次
            time.sleep(10)
            current_ids = mailbox.get_current_ids(email_account)
            print(f"手动检查 {i+1}: 邮件数={len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 找到邮件!")
                
                # 再次尝试wait_for_code
                try:
                    code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
                    print(f"✅ 再次wait_for_code成功: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 Grok注册成功!")
                    
                    return True
                    
                except Exception as e2:
                    print(f"❌ 再次wait_for_code失败: {e2}")
                
                break
    
    return False


def main():
    """主函数"""
    print("🎯 使用wait_for_code但增加等待时间")
    print("=" * 80)
    
    success = use_wait_for_code_long()
    
    if success:
        print("\n🎉 成功!")
        return 0
    else:
        print("\n❌ 失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
