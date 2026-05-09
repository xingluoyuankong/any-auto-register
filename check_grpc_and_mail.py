#!/usr/bin/env python3
"""
检查gRPC请求和邮件读取问题
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_grpc_and_mail():
    """检查gRPC请求和邮件读取问题"""
    print("🔍 检查gRPC请求和邮件读取问题")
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
    
    # 检查_grpc_post方法
    print("🔄 检查_grpc_post方法...")
    
    try:
        import inspect
        source = inspect.getsource(grok._grpc_post)
        print("_grpc_post源码:")
        print(source[:500] + "...")
    except Exception as e:
        print(f"无法获取_grpc_post源码: {e}")
    
    # 发送OTP
    print("🔄 发送OTP...")
    result = grok.step1_send_otp(email)
    print(f"返回结果: {result}")
    
    # 等待邮件系统更新
    print("🔄 等待邮件系统更新...")
    time.sleep(10)
    
    # 检查邮件状态
    current_ids = mailbox.get_current_ids(email_account)
    print(f"邮件数: {len(current_ids)}")
    
    if len(current_ids) > 0:
        mail_id = list(current_ids)[0]
        print(f"邮件ID: {mail_id}")
        
        # 检查FallbackMailbox的内部实现
        print("🔄 检查FallbackMailbox的内部实现...")
        
        # 检查邮箱服务的实际类型
        print(f"邮箱类型: {type(mailbox)}")
        print(f"邮箱模块: {type(mailbox).__module__}")
        
        # 检查是否有内部属性
        internal_attrs = [attr for attr in dir(mailbox) if attr.startswith('_') and not attr.startswith('__')]
        print(f"内部属性: {internal_attrs}")
        
        # 检查providers属性
        if hasattr(mailbox, 'providers'):
            print(f"providers: {mailbox.providers}")
        
        # 尝试访问内部邮箱实例
        for attr in internal_attrs:
            try:
                internal_obj = getattr(mailbox, attr)
                print(f"{attr}: {type(internal_obj)}")
                
                if hasattr(internal_obj, '_fetch_mail_body'):
                    print(f"  ✅ {attr} 有 _fetch_mail_body 方法")
                    
                    try:
                        content = internal_obj._fetch_mail_body(int(mail_id))
                        print(f"  ✅ 成功获取内容: {content[:200]}...")
                        
                        # 查找验证码
                        import re
                        match = re.search(r'\b(\d{6})\b', content)
                        if match:
                            code = match.group(1)
                            print(f"  ✅ 找到验证码: {code}")
                            
                            # 完成注册
                            step2_result = grok.step2_verify_otp(email, code, result)
                            step3_result = grok.step3_signup(step2_result)
                            step4_result = grok.step4_set_cookies(step3_result)
                            print("  🎉 通过内部对象注册成功!")
                            
                            return True
                    
                    except Exception as e:
                        print(f"  ❌ 使用内部对象失败: {e}")
                
                if hasattr(internal_obj, 'wait_for_code'):
                    print(f"  ✅ {attr} 有 wait_for_code 方法")
                    
                    try:
                        code = internal_obj.wait_for_code(email_account, keyword="grok", timeout=30)
                        print(f"  ✅ 内部wait_for_code成功: {code}")
                        
                        # 完成注册
                        step2_result = grok.step2_verify_otp(email, code, result)
                        step3_result = grok.step3_signup(step2_result)
                        step4_result = grok.step4_set_cookies(step3_result)
                        print("  🎉 通过内部对象注册成功!")
                        
                        return True
                    
                    except Exception as e:
                        print(f"  ❌ 内部wait_for_code失败: {e}")
            
            except Exception as e:
                print(f"访问 {attr} 失败: {e}")
    
    else:
        print("❌ 没有邮件")
    
    return False


def main():
    """主函数"""
    print("🎯 检查gRPC请求和邮件读取问题")
    print("=" * 80)
    
    success = check_grpc_and_mail()
    
    if success:
        print("\n🎉 找到了解决方案!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
