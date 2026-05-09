#!/usr/bin/env python3
"""
调试邮箱创建过程
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def debug_mailbox_creation():
    """调试邮箱创建过程"""
    print("🔍 调试邮箱创建过程")
    print("=" * 60)
    
    try:
        from core.base_mailbox import create_mailbox
        
        # 检查create_mailbox的实现
        import inspect
        source = inspect.getsource(create_mailbox)
        print("create_mailbox源码:")
        print(source[:500] + "...")
        
        # 创建邮箱并检查类型
        mailbox = create_mailbox("guerrillamail_api", {})
        print(f"邮箱类型: {type(mailbox)}")
        print(f"邮箱模块: {type(mailbox).__module__}")
        
        # 检查是否有GuerrillaMail类
        try:
            from core.base_mailbox import GuerrillaMail
            print("✅ GuerrillaMail类存在")
            
            # 直接创建GuerrillaMail
            direct_mailbox = GuerrillaMail()
            print(f"直接创建类型: {type(direct_mailbox)}")
            
            # 测试直接创建的方法
            email_account = direct_mailbox.get_email()
            print(f"直接创建邮箱: {email_account.email}")
            
            # 测试_fetch_mail_body
            if hasattr(direct_mailbox, '_fetch_mail_body'):
                print("✅ 直接创建有_fetch_mail_body方法")
            else:
                print("❌ 直接创建没有_fetch_mail_body方法")
                
        except ImportError as e:
            print(f"❌ GuerrillaMail类不存在: {e}")
        
        # 检查FallbackMailbox
        try:
            from core.base_mailbox import FallbackMailbox
            print("✅ FallbackMailbox类存在")
            
            # 检查FallbackMailbox的方法
            methods = [m for m in dir(FallbackMailbox) if not m.startswith('_')]
            print(f"FallbackMailbox方法: {methods}")
            
        except ImportError as e:
            print(f"❌ FallbackMailbox类不存在: {e}")
        
    except Exception as e:
        print(f"❌ 调试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")


def test_direct_guerrilla():
    """测试直接使用GuerrillaMail"""
    print("\n🧪 测试直接使用GuerrillaMail")
    print("=" * 60)
    
    try:
        from core.base_mailbox import GuerrillaMail
        from platforms.grok.core import GrokRegister
        from core.base_captcha import create_captcha_solver
        
        # 直接创建GuerrillaMail
        mailbox = GuerrillaMail()
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # Step 1
        result = grok.step1_send_otp(email)
        print("✅ OTP发送成功")
        
        # 等待邮件
        import time
        time.sleep(3)
        
        # 获取邮件
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            mail_id = list(current_ids)[0]
            print(f"邮件ID: {mail_id}")
            
            # 使用直接创建的mailbox的_fetch_mail_body
            try:
                mail_content = mailbox._fetch_mail_body(int(mail_id))
                print(f"✅ 获取邮件内容成功")
                print(f"邮件内容: {mail_content[:200]}...")
                
                # 查找验证码
                import re
                match = re.search(r'\b(\d{6})\b', mail_content)
                if match:
                    code = match.group(1)
                    print(f"✅ 找到验证码: {code}")
                    
                    # 完成注册
                    step2_result = grok.step2_verify_otp(email, code, result)
                    step3_result = grok.step3_signup(step2_result)
                    step4_result = grok.step4_set_cookies(step3_result)
                    print("🎉 Grok注册完全成功!")
                    
                    return True
                
            except Exception as e:
                print(f"❌ 获取邮件内容失败: {e}")
        
    except Exception as e:
        print(f"❌ 直接测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 调试邮箱创建过程")
    print("=" * 80)
    
    # 调试创建过程
    debug_mailbox_creation()
    
    # 直接测试
    success = test_direct_guerrilla()
    
    if success:
        print("\n🎉 直接使用GuerrillaMail成功!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
