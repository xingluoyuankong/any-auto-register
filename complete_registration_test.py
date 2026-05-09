#!/usr/bin/env python3
"""
使用能工作的邮箱服务完成完整注册测试
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def complete_grok_registration():
    """使用guerrillamail完成Grok注册"""
    print("🎯 使用guerrillamail完成Grok注册")
    print("=" * 60)
    
    try:
        from platforms.grok.core import GrokRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用能工作的邮箱服务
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
        print(f"✅ OTP发送成功")
        
        # 立即检查邮件
        print("📧 检查邮件...")
        import time
        time.sleep(3)  # 只等3秒
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ 收到邮件!")
            
            # 查看邮件内容
            latest_mail = list(current_ids)[0]
            content = mailbox.get_mail_content(email_account, latest_mail)
            print(f"主题: {content.get('subject', 'N/A')}")
            print(f"发件人: {content.get('from', 'N/A')}")
            
            # 查找验证码
            import re
            code_match = re.search(r'\b(\d{6})\b', content.get('subject', '') + ' ' + content.get('body', ''))
            if code_match:
                code = code_match.group(1)
                print(f"✅ 找到验证码: {code}")
                
                # Step 2: 验证OTP
                print("🔄 Step 2: 验证OTP...")
                step2_result = grok.step2_verify_otp(email, code, result)
                print(f"✅ OTP验证成功")
                
                # Step 3: 完成注册
                print("🔄 Step 3: 完成注册...")
                step3_result = grok.step3_signup(step2_result)
                print(f"✅ 注册成功")
                
                # Step 4: 设置cookies
                print("🔄 Step 4: 设置cookies...")
                step4_result = grok.step4_set_cookies(step3_result)
                print(f"🎉 Grok注册完全成功!")
                
                return True
            else:
                print("❌ 邮件中没有验证码")
                print(f"邮件内容: {content.get('body', '')[:200]}")
        else:
            print("❌ 没有收到邮件")
        
    except Exception as e:
        print(f"❌ Grok注册失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def complete_cursor_registration():
    """使用guerrillamail完成Cursor注册"""
    print("\n🎯 使用guerrillamail完成Cursor注册")
    print("=" * 60)
    
    try:
        from platforms.cursor.core import CursorRegister
        
        # 使用能工作的邮箱服务
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 邮箱: {email}")
        
        cursor = CursorRegister(proxy=None, log_fn=print)
        
        # Step 1: 获取session
        print("🔄 Step 1: 获取session...")
        session_data = cursor.step1_get_session()
        print(f"✅ Session获取成功")
        
        # Step 2: 提交邮箱
        print("🔄 Step 2: 提交邮箱...")
        result = cursor.step2_submit_email(email, session_data)
        print(f"✅ 邮箱提交成功")
        
        # 检查邮件
        print("📧 检查邮件...")
        import time
        time.sleep(3)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ 收到邮件!")
            
            # 查看邮件内容
            latest_mail = list(current_ids)[0]
            content = mailbox.get_mail_content(email_account, latest_mail)
            print(f"主题: {content.get('subject', 'N/A')}")
            
            # 查找验证码
            import re
            code_match = re.search(r'\b(\d{6})\b', content.get('subject', '') + ' ' + content.get('body', ''))
            if code_match:
                code = code_match.group(1)
                print(f"✅ 找到验证码: {code}")
                
                # Step 3: 提交密码
                print("🔄 Step 3: 提交密码...")
                password = "TestPassword123!"
                step3_result = cursor.step3_submit_password(password, code, result)
                print(f"✅ 密码提交成功")
                
                # Step 4: 提交OTP
                print("🔄 Step 4: 提交OTP...")
                step4_result = cursor.step4_submit_otp(code, step3_result)
                print(f"✅ OTP提交成功")
                
                # Step 5: 获取token
                print("🔄 Step 5: 获取token...")
                token = cursor.step5_get_token(step4_result)
                print(f"🎉 Cursor注册完全成功! Token: {token}")
                
                return True
            else:
                print("❌ 邮件中没有验证码")
        else:
            print("❌ 没有收到邮件")
        
    except Exception as e:
        print(f"❌ Cursor注册失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 完整注册测试器")
    print("=" * 80)
    print("📋 使用能工作的邮箱服务 (guerrillamail)")
    print("=" * 80)
    
    # 测试Grok
    grok_success = complete_grok_registration()
    
    # 测试Cursor
    cursor_success = complete_cursor_registration()
    
    print(f"\n📊 完整测试结果:")
    print("=" * 80)
    print(f"Grok: {'✅ 成功' if grok_success else '❌ 失败'}")
    print(f"Cursor: {'✅ 成功' if cursor_success else '❌ 失败'}")
    
    success_count = sum([grok_success, cursor_success])
    
    if success_count > 0:
        print(f"\n🎉 有 {success_count} 个平台注册成功!")
        print("✅ 问题解决了: 邮箱服务是关键")
        print("✅ guerrillamail 可以正常接收验证码")
        return 0
    else:
        print(f"\n❌ 所有平台都失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
