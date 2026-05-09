#!/usr/bin/env python3
"""
快速验证Windsurf注册流程 - 单线程测试1-2个邮箱服务
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from providers.registry import load_all, list_registered
load_all()

from platforms.windsurf.browser_register import WindsurfBrowserRegister

def test_single(provider_name: str):
    """测试单个服务"""
    print(f"\n{'='*60}")
    print(f"🧪 测试: {provider_name}")
    print(f"{'='*60}")
    
    registry = list_registered("mailbox")
    if provider_name not in registry:
        print(f"❌ 未找到提供商: {provider_name}")
        return
    
    cls = registry[provider_name]
    mailbox = None
    account = None
    
    try:
        # 1. 创建邮箱
        print("[1] 创建邮箱...")
        mailbox = cls()
        account = mailbox.get_email()
        print(f"  ✅ 邮箱: {account.email}")
        
        # 2. 定义OTP回调
        def otp_callback():
            print("  📧 等待OTP邮件 (最多60秒)...")
            before_ids = mailbox.get_current_ids(account)
            code = mailbox.wait_for_code(
                account,
                keyword="windsurf|verification",
                timeout=60,
                before_ids=before_ids,
                code_pattern=r"\d{6}"
            )
            print(f"  ✅ 收到OTP: {code}")
            return code
        
        # 3. 注册Windsurf
        print("[2] 启动Windsurf注册...")
        register = WindsurfBrowserRegister(
            headless=True,
            proxy=None,
            otp_callback=otp_callback,
            log_fn=lambda msg: print(f"    🌐 {msg}")
        )
        
        result = register.run(
            email=account.email,
            password="TestPass123!A",
            name="Test User"
        )
        
        print(f"\n🎉 注册成功!")
        print(f"   Session: {result.get('session_token', 'N/A')[:30]}...")
        return True
        
    except Exception as e:
        print(f"\n❌ 失败: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    # 测试一个服务
    test_single("onesecmail_api")
