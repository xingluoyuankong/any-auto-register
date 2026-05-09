#!/usr/bin/env python3
"""
修复Cursor注册问题
Cursor收到了邮件，但验证码获取失败
"""
import sys
import os
import time
import re

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fix_cursor_registration():
    """修复Cursor注册问题"""
    print("🎯 修复Cursor注册问题")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    try:
        from platforms.cursor.core import CursorRegister
        from core.base_mailbox import create_mailbox
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        cursor = CursorRegister(proxy=None, log_fn=print)
        
        # Step 1: 获取session
        print("🔄 Step 1: 获取session...")
        session_data = cursor.step1_get_session()
        print("✅ Session获取成功")
        
        # Step 2: 提交邮箱
        print("🔄 Step 2: 提交邮箱...")
        result = cursor.step2_submit_email(email, session_data)
        print("✅ 邮箱提交成功")
        
        # 等待邮件
        print("🔄 等待邮件...")
        time.sleep(10)
        
        # 检查邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ Cursor收到邮件!")
            mail_id = list(current_ids)[0]
            print(f"邮件ID: {mail_id}")
            
            # 访问内部GuerrillaMailbox
            print("🔄 访问内部GuerrillaMailbox...")
            
            guerrilla_mailbox = None
            for provider_name, provider_obj in mailbox.providers:
                if 'guerrillamail' in provider_name.lower():
                    guerrilla_mailbox = provider_obj
                    break
            
            if guerrilla_mailbox and hasattr(guerrilla_mailbox, '_fetch_mail_body'):
                print("✅ 找到内部GuerrillaMailbox")
                
                try:
                    content = guerrilla_mailbox._fetch_mail_body(int(mail_id))
                    print(f"✅ 获取邮件内容成功")
                    print(f"邮件内容: {content[:300]}...")
                    
                    # 查找验证码
                    match = re.search(r'\b(\d{6})\b', content)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # 完成注册
                        print("🔄 Step 3: 提交密码...")
                        password = "TestPassword123!"
                        step3_result = cursor.step3_submit_password(password, code, result)
                        print("✅ 密码提交成功")
                        
                        print("🔄 Step 4: 提交OTP...")
                        step4_result = cursor.step4_submit_otp(code, step3_result)
                        print("✅ OTP提交成功")
                        
                        print("🔄 Step 5: 获取token...")
                        token = cursor.step5_get_token(step4_result)
                        print(f"🎉 Cursor注册完全成功! Token: {token}")
                        
                        return True
                    else:
                        print("❌ 邮件中没有验证码")
                
                except Exception as e:
                    print(f"❌ 获取邮件内容失败: {e}")
            
            # 尝试不同的关键词
            print("🔄 尝试不同的关键词...")
            
            keywords = ["cursor", "verification", "code", "otp", "confirm"]
            
            for keyword in keywords:
                try:
                    print(f"  尝试关键词: {keyword}")
                    code = mailbox.wait_for_code(email_account, keyword=keyword, timeout=15)
                    print(f"  ✅ 找到验证码: {code}")
                    
                    # 完成注册
                    step3_result = cursor.step3_submit_password("TestPassword123!", code, result)
                    step4_result = cursor.step4_submit_otp(code, step3_result)
                    token = cursor.step5_get_token(step4_result)
                    print(f"  🎉 使用关键词 '{keyword}' 注册成功!")
                    
                    return True
                    
                except Exception as e:
                    print(f"  ❌ 关键词 '{keyword}' 失败: {e}")
            
            # 增加等待时间
            print("🔄 增加等待时间...")
            
            for i in range(6):  # 再等待30秒
                time.sleep(5)
                current_ids = mailbox.get_current_ids(email_account)
                print(f"等待 {(i+1)*5}秒: 邮件数={len(current_ids)}")
                
                if current_ids:
                    try:
                        code = mailbox.wait_for_code(email_account, keyword="cursor", timeout=10)
                        print(f"✅ 延迟获取验证码: {code}")
                        
                        # 完成注册
                        step3_result = cursor.step3_submit_password("TestPassword123!", code, result)
                        step4_result = cursor.step4_submit_otp(code, step3_result)
                        token = cursor.step5_get_token(step4_result)
                        print("🎉 Cursor延迟注册成功!")
                        
                        return True
                    
                    except Exception as e:
                        print(f"❌ 延迟获取失败: {e}")
        
        else:
            print("❌ Cursor没有收到邮件")
    
    except Exception as e:
        print(f"❌ Cursor注册失败: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 修复Cursor注册问题")
    print("=" * 80)
    
    success = fix_cursor_registration()
    
    if success:
        print("\n🎉 Cursor注册成功!")
        print("✅ 找到了工作的平台!")
        return 0
    else:
        print("\n❌ Cursor注册失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
