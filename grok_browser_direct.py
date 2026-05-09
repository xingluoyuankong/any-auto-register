#!/usr/bin/env python3
"""
Grok 浏览器注册 - 直接运行版
绕过任务系统的验证码 provider 配置检查
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver

def register_grok_browser():
    """直接运行 Grok 浏览器注册"""
    print("=" * 70)
    print("Grok 浏览器注册 - 直接运行版")
    print("=" * 70)
    
    try:
        # 1. 创建验证码 solver (使用免费方案)
        print("[1/5] 创建验证码 solver...")
        try:
            captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
            print("✅ 验证码 solver 创建成功")
        except Exception as e:
            print(f"⚠️ 免费验证码 solver 不可用: {e}")
            captcha_solver = None
        
        # 2. 创建邮箱
        print("[2/5] 创建临时邮箱...")
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        email = email_account.email
        print(f"✅ 邮箱: {email}")
        
        # 3. 导入并创建 Grok 浏览器注册器
        print("[3/5] 启动浏览器...")
        from platforms.grok.browser_register import GrokBrowserRegister
        
        def otp_callback():
            """获取验证码回调"""
            print("[OTP] 等待验证码邮件...")
            code = mailbox.wait_for_code(
                account=email_account,
                keyword="grok",
                timeout=120,
                code_pattern=r"\d{6}"
            )
            print(f"[OTP] 获取验证码: {code}")
            return code
        
        # 创建注册器 (可视模式)
        register = GrokBrowserRegister(
            headless=False,  # 可视模式
            proxy=None,
            otp_callback=otp_callback,
            log_fn=print
        )
        
        # 4. 执行注册
        print("[4/5] 开始注册流程...")
        result = register.run(email=email, password="")
        
        print("[5/5] 注册完成！")
        print("=" * 70)
        print(f"✅ 邮箱: {result.get('email', email)}")
        print(f"✅ 密码: {result.get('password', '')}")
        print(f"✅ SSO: {result.get('sso', '')[:60]}...")
        print("=" * 70)
        
        # 保存到文件
        with open("grok_accounts.txt", "a", encoding="utf-8") as f:
            f.write(f"{result.get('email', email)}|{result.get('password', '')}|{result.get('sso', '')}\n")
        print("账号已保存到 grok_accounts.txt")
        
        return True
        
    except Exception as e:
        print(f"❌ 注册失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = register_grok_browser()
    sys.exit(0 if success else 1)
