#!/usr/bin/env python3
"""
测试所有平台的真实注册流程
找到真正能工作的
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def test_cursor_real():
    """测试Cursor真实注册流程"""
    print("🔍 测试Cursor真实注册流程")
    print("=" * 60)
    
    try:
        from platforms.cursor.core import CursorRegister
        
        executor = ProtocolExecutor()
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # Cursor需要proxy参数，我们试试None
        cursor = CursorRegister(proxy=None, log_fn=print)
        
        # 记录初始邮件数
        initial_ids = mailbox.get_current_ids(email_account)
        print(f"初始邮件数: {len(initial_ids)}")
        
        print("🔄 Step 1: 获取session...")
        session_data = cursor.step1_get_session()
        print(f"✅ Step 1成功: {session_data}")
        
        print("🔄 Step 2: 提交邮箱...")
        result = cursor.step2_submit_email(email, session_data)
        print(f"✅ Step 2成功: {result}")
        
        # 检查邮件
        import time
        time.sleep(10)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"当前邮件数: {len(current_ids)}")
        
        if len(current_ids) > len(initial_ids):
            print("✅ Cursor发送了邮件!")
            
            # 查看邮件内容
            for mail_id in current_ids:
                try:
                    content = mailbox.get_mail_content(email_account, mail_id)
                    print(f"邮件 {mail_id}:")
                    print(f"  主题: {content.get('subject', 'N/A')}")
                    print(f"  发件人: {content.get('from', 'N/A')}")
                    
                    # 查找验证码
                    import re
                    code_patterns = [r'\b(\d{6})\b', r'code[:\s]+(\d{6})']
                    
                    for pattern in code_patterns:
                        match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                        if match:
                            code = match.group(1)
                            print(f"  ✅ 找到验证码: {code}")
                            
                            # 继续流程
                            print("🔄 Step 3: 提交密码...")
                            password = "TestPassword123!"
                            step3_result = cursor.step3_submit_password(password, code, result)
                            print(f"✅ Step 3成功: {step3_result}")
                            
                            print("🔄 Step 4: 提交OTP...")
                            step4_result = cursor.step4_submit_otp(code, step3_result)
                            print(f"✅ Step 4成功: {step4_result}")
                            
                            print("🔄 Step 5: 获取token...")
                            token = cursor.step5_get_token(step4_result)
                            print(f"🎉 Cursor注册成功! Token: {token}")
                            
                            return True
                    
                except Exception as e:
                    print(f"  读取邮件失败: {e}")
        else:
            print("❌ Cursor没有发送邮件")
        
        return False
        
    except Exception as e:
        print(f"❌ Cursor测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_grok_real():
    """测试Grok真实注册流程"""
    print("\n🔍 测试Grok真实注册流程")
    print("=" * 60)
    
    try:
        from platforms.grok.core import GrokRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # Grok需要captcha_solver参数
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # 记录初始邮件数
        initial_ids = mailbox.get_current_ids(email_account)
        print(f"初始邮件数: {len(initial_ids)}")
        
        print("🔄 Step 1: 发送OTP...")
        result = grok.step1_send_otp(email)
        print(f"✅ Step 1成功: {result}")
        
        # 检查邮件
        import time
        time.sleep(10)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"当前邮件数: {len(current_ids)}")
        
        if len(current_ids) > len(initial_ids):
            print("✅ Grok发送了邮件!")
            
            # 查看邮件内容
            for mail_id in current_ids:
                try:
                    content = mailbox.get_mail_content(email_account, mail_id)
                    print(f"邮件 {mail_id}:")
                    print(f"  主题: {content.get('subject', 'N/A')}")
                    
                    # 查找验证码
                    import re
                    code_patterns = [r'\b(\d{6})\b', r'code[:\s]+(\d{6})']
                    
                    for pattern in code_patterns:
                        match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                        if match:
                            code = match.group(1)
                            print(f"  ✅ 找到验证码: {code}")
                            
                            # 继续流程
                            print("🔄 Step 2: 验证OTP...")
                            step2_result = grok.step2_verify_otp(email, code, result)
                            print(f"✅ Step 2成功: {step2_result}")
                            
                            print("🔄 Step 3: 完成注册...")
                            step3_result = grok.step3_signup(step2_result)
                            print(f"✅ Step 3成功: {step3_result}")
                            
                            print("🔄 Step 4: 设置cookies...")
                            step4_result = grok.step4_set_cookies(step3_result)
                            print(f"🎉 Grok注册成功! {step4_result}")
                            
                            return True
                    
                except Exception as e:
                    print(f"  读取邮件失败: {e}")
        else:
            print("❌ Grok没有发送邮件")
        
        return False
        
    except Exception as e:
        print(f"❌ Grok测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_working_platforms():
    """测试所有可能有工作的平台"""
    print("🎯 测试所有可能有工作的平台")
    print("=" * 80)
    
    results = {}
    
    # 测试Cursor
    cursor_success = test_cursor_real()
    results["cursor"] = cursor_success
    
    # 测试Grok
    grok_success = test_grok_real()
    results["grok"] = grok_success
    
    # 测试Windsurf（如果有）
    try:
        print("\n🔍 测试Windsurf...")
        # 检查是否有Windsurf的实现
        import importlib
        windsurf_module = importlib.import_module("platforms.windsurf.core")
        
        if hasattr(windsurf_module, 'WindsurfRegister'):
            print("✅ 找到WindsurfRegister")
            # 这里可以测试Windsurf
            results["windsurf"] = "待测试"
        else:
            print("❌ 没有WindsurfRegister")
            results["windsurf"] = "无实现"
            
    except Exception as e:
        print(f"❌ Windsurf测试失败: {e}")
        results["windsurf"] = "错误"
    
    return results


def main():
    """主函数"""
    print("🎯 测试所有平台的真实注册流程")
    print("=" * 80)
    
    results = test_working_platforms()
    
    print(f"\n📊 测试结果总结:")
    print("=" * 80)
    
    working_count = 0
    for platform, result in results.items():
        if result is True:
            print(f"{platform}: ✅ 成功")
            working_count += 1
        elif result is False:
            print(f"{platform}: ❌ 失败")
        else:
            print(f"{platform}: ⚠️ {result}")
    
    print(f"\n🎯 总结:")
    print(f"✅ 完全成功: {working_count} 个平台")
    
    if working_count > 0:
        print(f"🎉 找到了可以工作的注册流程!")
        return 0
    else:
        print(f"❌ 所有平台都有问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
