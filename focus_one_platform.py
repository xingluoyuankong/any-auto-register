#!/usr/bin/env python3
"""
集中测试一个平台 - Grok
找到完整工作流程
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def focus_grok_complete():
    """专注于Grok完整注册"""
    print("🎯 专注于Grok完整注册")
    print("=" * 60)
    
    try:
        from platforms.grok.core import GrokRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用guerrillamail（之前发现能收到邮件）
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 邮箱: {email}")
        
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # Step 1: 发送OTP
        print("🔄 Step 1: 发送OTP...")
        result = grok.step1_send_otp(email)
        print(f"✅ Step 1完成")
        
        # Step 2: 获取验证码 - 直接用wait_for_code
        print("🔄 Step 2: 获取验证码...")
        import time
        time.sleep(5)  # 等待5秒
        
        try:
            code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
            print(f"✅ 获取验证码: {code}")
            
            # Step 3: 验证OTP
            print("🔄 Step 3: 验证OTP...")
            step2_result = grok.step2_verify_otp(email, code, result)
            print(f"✅ OTP验证成功")
            
            # Step 4: 完成注册
            print("🔄 Step 4: 完成注册...")
            step3_result = grok.step3_signup(step2_result)
            print(f"✅ 注册成功")
            
            # Step 5: 设置cookies
            print("🔄 Step 5: 设置cookies...")
            step4_result = grok.step4_set_cookies(step3_result)
            print(f"🎉 Grok注册完全成功!")
            
            return True
            
        except Exception as e:
            print(f"❌ 获取验证码失败: {e}")
            
            # 手动检查邮件
            print("🔄 手动检查邮件...")
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 有邮件，但wait_for_code有问题")
                # 尝试直接提取验证码
                # 这里需要找到正确的方法获取邮件内容
            else:
                print("❌ 确实没有邮件")
        
    except Exception as e:
        print(f"❌ Grok注册失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 集中测试一个平台")
    print("=" * 80)
    
    success = focus_grok_complete()
    
    if success:
        print("\n🎉 Grok注册成功!")
        return 0
    else:
        print("\n❌ Grok注册失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
