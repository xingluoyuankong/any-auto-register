#!/usr/bin/env python3
"""
根本原因分析 - 不等待，直接检查所有问题
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_proxy_issues():
    """检查代理问题"""
    print("🔍 检查代理问题")
    print("=" * 50)
    
    # 检查环境变量
    import os
    proxy_vars = ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']
    
    for var in proxy_vars:
        value = os.environ.get(var)
        if value:
            print(f"发现代理: {var}={value}")
        else:
            print(f"无代理: {var}")
    
    # 检查网络连接
    try:
        import requests
        r = requests.get("https://httpbin.org/ip", timeout=5)
        ip_info = r.json()
        print(f"当前IP: {ip_info}")
    except Exception as e:
        print(f"网络检查失败: {e}")


def check_code_parameters():
    """检查代码参数问题"""
    print("\n🔍 检查代码参数问题")
    print("=" * 50)
    
    # 检查Grok参数
    try:
        from platforms.grok.core import GrokRegister
        import inspect
        
        sig = inspect.signature(GrokRegister.__init__)
        print(f"Grok构造函数参数: {list(sig.parameters.keys())}")
        
        # 检查必需参数
        for param_name, param in sig.parameters.items():
            if param.default == inspect.Parameter.empty and param_name != 'self':
                print(f"必需参数: {param_name}")
        
    except Exception as e:
        print(f"Grok检查失败: {e}")
    
    # 检查邮箱服务
    try:
        from core.base_mailbox import create_mailbox
        
        # 检查可用的邮箱服务
        mailbox_types = [
            "temp_mail_api_new",
            "maildrop_cc_api", 
            "tempmail_api_free_api",
            "guerrillamail_api"
        ]
        
        for mailbox_type in mailbox_types:
            try:
                mailbox = create_mailbox(mailbox_type, {})
                email_account = mailbox.get_email()
                print(f"✅ {mailbox_type}: {email_account.email}")
                
                # 检查方法
                methods = [m for m in dir(mailbox) if not m.startswith('_') and 'mail' in m.lower()]
                print(f"  邮件方法: {methods}")
                
            except Exception as e:
                print(f"❌ {mailbox_type}: {e}")
    
    except Exception as e:
        print(f"邮箱服务检查失败: {e}")


def check_request_headers():
    """检查请求头问题"""
    print("\n🔍 检查请求头问题")
    print("=" * 50)
    
    try:
        from core.executors.protocol import ProtocolExecutor
        
        executor = ProtocolExecutor()
        
        # 检查executor的headers
        if hasattr(executor, 'session'):
            if hasattr(executor.session, 'headers'):
                print(f"Executor headers: {executor.session.headers}")
            else:
                print("Executor session没有headers")
        else:
            print("Executor没有session")
        
        # 检查默认User-Agent
        try:
            import requests
            default_ua = requests.utils.default_user_agent()
            print(f"默认User-Agent: {default_ua}")
        except:
            print("无法获取默认User-Agent")
    
    except Exception as e:
        print(f"请求头检查失败: {e}")


def check_domain_blocking():
    """检查域名屏蔽问题"""
    print("\n🔍 检查域名屏蔽问题")
    print("=" * 50)
    
    domains_to_check = [
        "https://grok.x.ai",
        "https://x.ai",
        "https://auth0.com",
        "https://api.grok.com"
    ]
    
    try:
        import requests
        
        for domain in domains_to_check:
            try:
                r = requests.get(domain, timeout=5)
                print(f"✅ {domain}: {r.status_code}")
            except requests.exceptions.ConnectionError:
                print(f"❌ {domain}: 连接被拒绝")
            except requests.exceptions.Timeout:
                print(f"⏰ {domain}: 超时")
            except Exception as e:
                print(f"❌ {domain}: {e}")
    
    except Exception as e:
        print(f"域名检查失败: {e}")


def quick_test_working_combination():
    """快速测试工作组合"""
    print("\n🎯 快速测试工作组合")
    print("=" * 50)
    
    try:
        # 测试最简单的组合
        from platforms.grok.core import GrokRegister
        from core.base_captcha import create_captcha_solver
        
        # 尝试不同的邮箱服务
        for mailbox_type in ["temp_mail_api_new", "maildrop_cc_api"]:
            try:
                print(f"\n测试组合: Grok + {mailbox_type}")
                
                mailbox = create_mailbox(mailbox_type, {})
                email_account = mailbox.get_email()
                email = email_account.email
                
                captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
                
                grok = GrokRegister(
                    captcha_solver=captcha_solver,
                    yescaptcha_key=None,
                    proxy=None,
                    log_fn=lambda x: None  # 静默
                )
                
                # 只测试第一步
                result = grok.step1_send_otp(email)
                print(f"✅ 第一步成功: {result}")
                
                # 立即检查邮件（不等待）
                current_ids = mailbox.get_current_ids(email_account)
                if len(current_ids) > 0:
                    print(f"✅ 立即收到邮件: {len(current_ids)}封")
                    return True
                else:
                    print(f"❌ 没有立即收到邮件")
                
            except Exception as e:
                print(f"❌ 组合失败: {e}")
    
    except Exception as e:
        print(f"快速测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 根本原因分析")
    print("=" * 80)
    print("📋 不等待，直接检查所有问题")
    print("=" * 80)
    
    # 检查所有可能的问题
    check_proxy_issues()
    check_code_parameters()
    check_request_headers()
    check_domain_blocking()
    
    # 快速测试
    working = quick_test_working_combination()
    
    print(f"\n📊 分析结果:")
    print("=" * 80)
    
    if working:
        print("✅ 找到了工作的组合!")
        return 0
    else:
        print("❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
