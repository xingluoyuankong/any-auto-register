#!/usr/bin/env python3
"""
检查邮箱服务的正确方法
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox


def check_mailbox_methods():
    """检查邮箱服务的方法"""
    print("🔍 检查邮箱服务方法")
    print("=" * 60)
    
    try:
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        print(f"邮箱类型: {type(mailbox)}")
        print(f"邮箱账户类型: {type(email_account)}")
        
        # 检查所有方法
        methods = [method for method in dir(mailbox) if not method.startswith('_')]
        print(f"邮箱服务方法: {methods}")
        
        account_methods = [method for method in dir(email_account) if not method.startswith('_')]
        print(f"邮箱账户方法: {account_methods}")
        
        # 测试获取邮件
        print("\n🔄 测试获取邮件...")
        
        # 获取当前邮件ID
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件ID: {current_ids}")
        print(f"邮件ID类型: {type(current_ids)}")
        
        if current_ids:
            mail_id = list(current_ids)[0]
            print(f"测试邮件ID: {mail_id}")
            
            # 尝试不同的方法获取邮件内容
            methods_to_try = [
                'get_mail_content',
                'get_mail',
                'get_content',
                'read_mail',
                'fetch_mail',
                'get_message'
            ]
            
            for method_name in methods_to_try:
                if hasattr(mailbox, method_name):
                    try:
                        method = getattr(mailbox, method_name)
                        content = method(email_account, mail_id)
                        print(f"✅ {method_name} 成功: {type(content)}")
                        if hasattr(content, 'get'):
                            print(f"  主题: {content.get('subject', 'N/A')}")
                            print(f"  发件人: {content.get('from', 'N/A')}")
                            print(f"  内容: {str(content)[:100]}...")
                        break
                    except Exception as e:
                        print(f"❌ {method_name} 失败: {e}")
                else:
                    print(f"❌ 没有 {method_name} 方法")
        
        # 检查是否有wait_for_code方法
        if hasattr(mailbox, 'wait_for_code'):
            print("✅ 有 wait_for_code 方法")
            try:
                # 测试wait_for_code
                import time
                time.sleep(2)
                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=10)
                print(f"✅ wait_for_code 成功: {code}")
                return True
            except Exception as e:
                print(f"❌ wait_for_code 失败: {e}")
        else:
            print("❌ 没有 wait_for_code 方法")
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def test_simple_registration():
    """测试简单注册流程"""
    print("\n🎯 测试简单注册流程")
    print("=" * 60)
    
    try:
        from platforms.grok.core import GrokRegister
        from core.base_captcha import create_captcha_solver
        
        # 使用guerrillamail
        mailbox = create_mailbox("guerrillamail_api", {})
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
        
        # 直接使用wait_for_code
        if hasattr(mailbox, 'wait_for_code'):
            print("🔄 使用wait_for_code获取验证码...")
            try:
                code = mailbox.wait_for_code(email_account, keyword="grok", timeout=30)
                print(f"✅ 获取验证码: {code}")
                
                # 验证OTP
                step2_result = grok.step2_verify_otp(email, code, result)
                print("✅ OTP验证成功")
                
                # 完成注册
                step3_result = grok.step3_signup(step2_result)
                print("✅ 注册成功")
                
                step4_result = grok.step4_set_cookies(step3_result)
                print("🎉 Grok注册完全成功!")
                
                return True
                
            except Exception as e:
                print(f"❌ wait_for_code失败: {e}")
        else:
            print("❌ 没有wait_for_code方法")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 邮箱服务方法检查器")
    print("=" * 80)
    
    # 检查方法
    check_mailbox_methods()
    
    # 测试简单注册
    success = test_simple_registration()
    
    print(f"\n📊 检查结果:")
    print("=" * 80)
    
    if success:
        print("🎉 找到了正确的方法!")
        return 0
    else:
        print("❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
