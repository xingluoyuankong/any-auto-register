#!/usr/bin/env python3
"""
调试Grok OTP发送是否真的发送了邮件
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def debug_grok_otp_real():
    """调试Grok OTP发送是否真的发送了邮件"""
    print("🔍 调试Grok OTP发送是否真的发送了邮件")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 创建多个邮箱测试
    print("🔄 创建多个邮箱测试...")
    
    for test_num in range(3):
        print(f"\n--- 测试 {test_num+1} ---")
        
        # 创建邮箱
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"邮箱: {email}")
        
        # 检查初始状态
        initial_ids = mailbox.get_current_ids(email_account)
        print(f"初始邮件数: {len(initial_ids)}")
        
        # 创建Grok实例
        grok = GrokRegister(
            captcha_solver=captcha_solver,
            yescaptcha_key=None,
            proxy=None,
            log_fn=print
        )
        
        # 发送OTP前检查网络
        print("🔄 检查网络连接...")
        try:
            import requests
            response = requests.get("https://grok.x.ai", timeout=10)
            print(f"Grok网站状态: {response.status_code}")
        except Exception as e:
            print(f"网络连接失败: {e}")
            continue
        
        # 发送OTP
        print("🔄 发送OTP...")
        start_time = time.time()
        
        result = grok.step1_send_otp(email)
        
        end_time = time.time()
        duration = end_time - start_time
        
        print(f"✅ OTP发送完成 (耗时: {duration:.2f}秒)")
        print(f"返回结果: {result}")
        print(f"返回类型: {type(result)}")
        
        # 立即检查邮件变化
        print("🔄 立即检查邮件变化...")
        
        mail_changes = []
        for i in range(6):  # 检查6次，每次5秒
            time.sleep(5)
            current_ids = mailbox.get_current_ids(email_account)
            mail_count = len(current_ids)
            mail_changes.append(mail_count)
            print(f"检查 {i+1} (等待 {(i+1)*5}秒): 邮件数={mail_count}")
            
            if mail_count != len(initial_ids):
                print(f"✅ 邮件数量变化! 从 {len(initial_ids)} 变为 {mail_count}")
                break
        
        print(f"邮件数量变化序列: {mail_changes}")
        
        # 分析结果
        if mail_changes[-1] == len(initial_ids):
            print("❌ 邮件数量没有变化，Grok可能没有发送邮件")
        elif mail_changes[-1] == 0:
            print("⚠️ 邮件数变成0，可能是新邮件覆盖了旧邮件")
        elif mail_changes[-1] > len(initial_ids):
            print("✅ 邮件数量增加，确实收到了新邮件")
        
        # 尝试不同的关键词
        print("🔄 尝试不同的关键词...")
        
        keywords = ["grok", "x.ai", "verification", "code", "otp"]
        
        for keyword in keywords:
            try:
                print(f"  尝试关键词: {keyword}")
                code = mailbox.wait_for_code(email_account, keyword=keyword, timeout=10)
                print(f"  ✅ 找到验证码: {code}")
                
                # 如果找到验证码，完成注册
                step2_result = grok.step2_verify_otp(email, code, result)
                step3_result = grok.step3_signup(step2_result)
                step4_result = grok.step4_set_cookies(step3_result)
                print(f"  🎉 使用关键词 '{keyword}' 注册成功!")
                
                return True
                
            except Exception as e:
                print(f"  ❌ 关键词 '{keyword}' 失败: {e}")
        
        # 检查Grok的step1_send_otp方法
        print("🔄 检查Grok的step1_send_otp方法...")
        
        try:
            import inspect
            source = inspect.getsource(grok.step1_send_otp)
            print("step1_send_otp源码:")
            print(source[:500] + "...")
        except Exception as e:
            print(f"无法获取源码: {e}")
        
        # 检查是否有网络请求
        print("🔄 检查是否有网络请求...")
        
        # 这里可以添加网络监控代码
        print("无法直接监控网络请求")
    
    return False


def test_real_email():
    """测试真实邮箱"""
    print("\n🔄 测试真实邮箱...")
    
    # 使用更真实的邮箱域名
    real_emails = [
        "test123@gmail.com",
        "demo456@yahoo.com", 
        "sample789@hotmail.com"
    ]
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    for email in real_emails:
        print(f"\n测试真实邮箱: {email}")
        
        try:
            result = grok.step1_send_otp(email)
            print(f"✅ 发送成功: {result}")
            
            # 等待一下
            time.sleep(3)
            
        except Exception as e:
            print(f"❌ 发送失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 调试Grok OTP发送是否真的发送了邮件")
    print("=" * 80)
    
    success1 = debug_grok_otp_real()
    success2 = test_real_email()
    
    if success1 or success2:
        print("\n🎉 找到了问题!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        print("💡 可能的原因:")
        print("  1. Grok检测到自动化行为，没有真正发送邮件")
        print("  2. 邮件服务被Grok屏蔽")
        print("  3. 网络环境问题")
        print("  4. Grok的OTP发送是假的")
        return 1


if __name__ == "__main__":
    sys.exit(main())
