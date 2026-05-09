#!/usr/bin/env python3
"""
测试其他平台是否有同样的检测问题
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def test_cursor_platform():
    """测试Cursor平台"""
    print("🎯 测试Cursor平台")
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
            
            # 尝试获取验证码
            try:
                code = mailbox.wait_for_code(email_account, keyword="cursor", timeout=30)
                print(f"✅ 获取验证码: {code}")
                
                # 完成注册
                step3_result = cursor.step3_submit_password("TestPassword123!", code, result)
                step4_result = cursor.step4_submit_otp(code, step3_result)
                token = cursor.step5_get_token(step4_result)
                print(f"🎉 Cursor注册成功! Token: {token}")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
        else:
            print("❌ Cursor没有收到邮件")
    
    except Exception as e:
        print(f"❌ Cursor测试失败: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
    
    return False


def test_tavily_platform():
    """测试Tavily平台"""
    print("\n🎯 测试Tavily平台")
    print("=" * 60)
    
    try:
        from platforms.tavily.core import TavilyRegister
        from core.executors.protocol import ProtocolExecutor
        from core.base_captcha import create_captcha_solver
        from core.base_mailbox import create_mailbox
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        tavily = TavilyRegister(executor=executor, captcha=captcha_solver, log_fn=print)
        
        # Step 1: 发送OTP
        print("🔄 Step 1: 发送OTP...")
        result = tavily.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        # 等待邮件
        print("🔄 等待邮件...")
        time.sleep(10)
        
        # 检查邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ Tavily收到邮件!")
            
            # 尝试获取验证码
            try:
                code = mailbox.wait_for_code(email_account, keyword="tavily", timeout=30)
                print(f"✅ 获取验证码: {code}")
                
                # 完成注册
                step2_result = tavily.step2_verify_otp(code, result)
                step3_result = tavily.step3_register(step2_result)
                api_key = tavily.step4_get_api_key(step3_result)
                print(f"🎉 Tavily注册成功! API Key: {api_key}")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
        else:
            print("❌ Tavily没有收到邮件")
    
    except Exception as e:
        print(f"❌ Tavily测试失败: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
    
    return False


def test_windsurf_platform():
    """测试Windsurf平台"""
    print("\n🎯 测试Windsurf平台")
    print("=" * 60)
    
    try:
        from platforms.windsurf.core import WindsurfRegister
        from core.base_mailbox import create_mailbox
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        windsurf = WindsurfRegister(proxy=None, log_fn=print)
        
        # Step 1: 发送OTP
        print("🔄 Step 1: 发送OTP...")
        result = windsurf.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        # 等待邮件
        print("🔄 等待邮件...")
        time.sleep(10)
        
        # 检查邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ Windsurf收到邮件!")
            
            # 尝试获取验证码
            try:
                code = mailbox.wait_for_code(email_account, keyword="windsurf", timeout=30)
                print(f"✅ 获取验证码: {code}")
                
                # 完成注册
                step2_result = windsurf.step2_verify_otp(email, code, result)
                step3_result = windsurf.step3_complete_registration(step2_result)
                print(f"🎉 Windsurf注册成功!")
                
                return True
            
            except Exception as e:
                print(f"❌ 获取验证码失败: {e}")
        else:
            print("❌ Windsurf没有收到邮件")
    
    except Exception as e:
        print(f"❌ Windsurf测试失败: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 测试其他平台是否有同样的检测问题")
    print("=" * 80)
    
    # 测试各个平台
    cursor_success = test_cursor_platform()
    tavily_success = test_tavily_platform()
    windsurf_success = test_windsurf_platform()
    
    print(f"\n📊 测试结果:")
    print("=" * 80)
    print(f"Cursor: {'✅ 成功' if cursor_success else '❌ 失败'}")
    print(f"Tavily: {'✅ 成功' if tavily_success else '❌ 失败'}")
    print(f"Windsurf: {'✅ 成功' if windsurf_success else '❌ 失败'}")
    
    success_count = sum([cursor_success, tavily_success, windsurf_success])
    
    if success_count > 0:
        print(f"\n🎉 有 {success_count} 个平台成功!")
        print("✅ 不是所有平台都有检测问题")
        return 0
    else:
        print(f"\n❌ 所有平台都有同样的检测问题")
        print("💡 可能需要:")
        print("  1. 使用真实邮箱")
        print("  2. 找到更隐蔽的临时邮箱服务")
        print("  3. 使用不同的注册策略")
        return 1


if __name__ == "__main__":
    sys.exit(main())
