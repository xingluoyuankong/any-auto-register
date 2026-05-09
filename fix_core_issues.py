#!/usr/bin/env python3
"""
修复核心问题：代理、User-Agent、域名访问
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fix_user_agent():
    """修复User-Agent问题"""
    print("🔧 修复User-Agent问题")
    print("=" * 50)
    
    # 真实浏览器User-Agent
    real_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    
    # 修改executor的User-Agent
    try:
        from core.executors.protocol import ProtocolExecutor
        
        # 创建自定义executor
        class FixedExecutor(ProtocolExecutor):
            def __init__(self):
                super().__init__()
                # 设置真实User-Agent
                if hasattr(self, 'session'):
                    self.session.headers.update({
                        'User-Agent': real_ua,
                        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                        'Accept-Language': 'en-US,en;q=0.9',
                        'Accept-Encoding': 'gzip, deflate',
                        'Connection': 'keep-alive',
                        'Upgrade-Insecure-Requests': '1',
                    })
        
        executor = FixedExecutor()
        print("✅ User-Agent修复成功")
        return executor
        
    except Exception as e:
        print(f"❌ User-Agent修复失败: {e}")
        return None


def test_fixed_executor():
    """测试修复后的executor"""
    print("\n🧪 测试修复后的executor")
    print("=" * 50)
    
    executor = fix_user_agent()
    
    if not executor:
        return False
    
    # 测试访问Grok
    try:
        r = executor.get("https://grok.x.ai", timeout=10)
        print(f"Grok访问: {r.status_code}")
        
        if r.status_code != 403:
            print("✅ 代理和User-Agent修复成功!")
            return True
        else:
            print("❌ 仍然是403")
            return False
            
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def test_without_proxy():
    """测试不使用代理"""
    print("\n🔧 测试不使用代理")
    print("=" * 50)
    
    # 临时移除代理
    old_vars = {}
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']
    
    for var in proxy_vars:
        old_vars[var] = os.environ.get(var)
        if var in os.environ:
            del os.environ[var]
    
    try:
        import requests
        
        # 真实浏览器headers
        headers = {
            'User-Agent': "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
        }
        
        # 测试Grok
        r = requests.get("https://grok.x.ai", headers=headers, timeout=10)
        print(f"无代理Grok访问: {r.status_code}")
        
        if r.status_code != 403:
            print("✅ 移除代理成功!")
            return True
        else:
            print("❌ 移除代理后仍然403")
            return False
            
    except Exception as e:
        print(f"❌ 无代理测试失败: {e}")
        return False
    
    finally:
        # 恢复代理设置
        for var, value in old_vars.items():
            if value:
                os.environ[var] = value


def quick_grok_test_fixed():
    """快速测试修复后的Grok"""
    print("\n🎯 快速测试修复后的Grok")
    print("=" * 50)
    
    try:
        # 移除代理
        old_vars = {}
        proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']
        for var in proxy_vars:
            old_vars[var] = os.environ.get(var)
            if var in os.environ:
                del os.environ[var]
        
        try:
            from platforms.grok.core import GrokRegister
            from core.base_captcha import create_captcha_solver
            from core.base_mailbox import create_mailbox
            
            # 使用修复的executor
            executor = fix_user_agent()
            if not executor:
                print("❌ 无法创建修复的executor")
                return False
            
            # 创建组件
            captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
            mailbox = create_mailbox("temp_mail_api_new", {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"邮箱: {email}")
            
            # 创建Grok实例（不使用代理）
            grok = GrokRegister(
                captcha_solver=captcha_solver,
                yescaptcha_key=None,
                proxy=None,  # 明确不使用代理
                log_fn=print
            )
            
            # 测试第一步
            print("🔄 测试第一步...")
            result = grok.step1_send_otp(email)
            print(f"✅ 第一步成功: {result}")
            
            # 立即检查邮件
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("🎉 修复成功! 收到邮件!")
                return True
            else:
                print("❌ 仍然没有邮件")
                return False
        
        finally:
            # 恢复代理
            for var, value in old_vars.items():
                if value:
                    os.environ[var] = value
    
    except Exception as e:
        print(f"❌ 快速测试失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 修复核心问题")
    print("=" * 80)
    print("📋 修复代理、User-Agent、域名访问问题")
    print("=" * 80)
    
    # 测试修复
    executor_ok = test_fixed_executor()
    no_proxy_ok = test_without_proxy()
    grok_ok = quick_grok_test_fixed()
    
    print(f"\n📊 修复结果:")
    print("=" * 80)
    print(f"Executor修复: {'✅' if executor_ok else '❌'}")
    print(f"移除代理: {'✅' if no_proxy_ok else '❌'}")
    print(f"Grok测试: {'✅' if grok_ok else '❌'}")
    
    if grok_ok:
        print("\n🎉 核心问题修复成功!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
