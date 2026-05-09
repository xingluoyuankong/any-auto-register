#!/usr/bin/env python3
"""
检查FallbackMailbox的所有方法
找到正确的方式读取邮件
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_fallback_methods():
    """检查FallbackMailbox的所有方法"""
    print("🔍 检查FallbackMailbox的所有方法")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from core.base_mailbox import create_mailbox
    
    # 创建邮箱
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"邮箱: {email}")
    print(f"邮箱类型: {type(mailbox)}")
    
    # 检查所有方法
    all_methods = [method for method in dir(mailbox) if not method.startswith('_')]
    print(f"所有方法: {all_methods}")
    
    # 检查私有方法
    private_methods = [method for method in dir(mailbox) if method.startswith('_') and 'mail' in method.lower()]
    print(f"私有邮件方法: {private_methods}")
    
    # 测试每个方法
    print("\n🔄 测试每个方法...")
    
    for method_name in all_methods:
        if method_name in ['get_email']:
            continue
            
        print(f"\n测试方法: {method_name}")
        
        try:
            method = getattr(mailbox, method_name)
            
            # 尝试不同的参数组合
            if method_name == 'get_current_ids':
                result = method(email_account)
                print(f"  结果: {result}")
                
            elif method_name == 'wait_for_code':
                print("  尝试wait_for_code...")
                try:
                    result = method(email_account, keyword="grok", timeout=5)
                    print(f"  结果: {result}")
                except Exception as e:
                    print(f"  失败: {e}")
                    
            elif method_name == 'wait_for_link':
                print("  尝试wait_for_link...")
                try:
                    result = method(email_account, keyword="grok", timeout=5)
                    print(f"  结果: {result}")
                except Exception as e:
                    print(f"  失败: {e}")
            
            else:
                # 尝试调用方法
                try:
                    sig = inspect.signature(method)
                    print(f"  参数: {list(sig.parameters.keys())}")
                    
                    if len(sig.parameters) == 0:
                        result = method()
                        print(f"  结果: {result}")
                    elif len(sig.parameters) == 1:
                        result = method(email_account)
                        print(f"  结果: {result}")
                    else:
                        print(f"  需要更多参数，跳过")
                        
                except Exception as e:
                    print(f"  调用失败: {e}")
        
        except Exception as e:
            print(f"  获取方法失败: {e}")
    
    # 检查私有方法
    print("\n🔄 测试私有方法...")
    
    for method_name in private_methods:
        print(f"\n测试私有方法: {method_name}")
        
        try:
            method = getattr(mailbox, method_name)
            
            if method_name == '_fetch_mail_body':
                # 尝试不同的参数
                try:
                    result = method(1)  # 只传mail_id
                    print(f"  结果(1个参数): {result[:100] if result else 'None'}")
                except Exception as e:
                    print(f"  失败(1个参数): {e}")
                
                try:
                    result = method(1, email_account)  # 传mail_id和account
                    print(f"  结果(2个参数): {result[:100] if result else 'None'}")
                except Exception as e:
                    print(f"  失败(2个参数): {e}")
            
            else:
                try:
                    result = method()
                    print(f"  结果: {result}")
                except Exception as e:
                    print(f"  失败: {e}")
        
        except Exception as e:
            print(f"  获取私有方法失败: {e}")
    
    # 发送OTP并测试
    print("\n🔄 发送OTP并测试...")
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    result = grok.step1_send_otp(email)
    print("✅ OTP发送成功")
    
    # 等待邮件
    time.sleep(10)
    
    # 再次检查邮件
    current_ids = mailbox.get_current_ids(email_account)
    print(f"发送后邮件数: {len(current_ids)}")
    
    if current_ids:
        mail_id = list(current_ids)[0]
        print(f"邮件ID: {mail_id}")
        
        # 再次测试所有方法
        for method_name in private_methods:
            if method_name == '_fetch_mail_body':
                try:
                    result = method(int(mail_id))
                    print(f"✅ {method_name} 成功: {result[:200] if result else 'None'}")
                    
                    # 查找验证码
                    import re
                    match = re.search(r'\b(\d{6})\b', result)
                    if match:
                        code = match.group(1)
                        print(f"✅ 找到验证码: {code}")
                        
                        # 完成注册
                        step2_result = grok.step2_verify_otp(email, code, result)
                        step3_result = grok.step3_signup(step2_result)
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("🎉 Grok注册成功!")
                        
                        return True
                
                except Exception as e:
                    print(f"❌ {method_name} 失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 检查FallbackMailbox的所有方法")
    print("=" * 80)
    
    import inspect
    success = check_fallback_methods()
    
    if success:
        print("\n🎉 找到正确的方法并成功注册!")
        return 0
    else:
        print("\n❌ 没有找到正确的方法")
        return 1


if __name__ == "__main__":
    sys.exit(main())
