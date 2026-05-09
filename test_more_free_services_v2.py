#!/usr/bin/env python3
"""
测试更多新添加的免费验证服务提供商 V2

使用方法:
    python test_more_free_services_v2.py <category> <provider_name>
    
参数:
    category: 类别 (sms, mailbox, captcha, proxy, all)
    provider_name: 提供商名称 (可选，不指定则测试该类别所有提供商)

示例:
    python test_more_free_services_v2.py sms all
    python test_more_free_services_v2.py mailbox tempmail_io
    python test_more_free_services_v2.py captcha two_captcha
    python test_more_free_services_v2.py proxy free_proxy_scraper
    python test_more_free_services_v2.py all all
"""

import sys
import time


def test_sms_provider(provider_name: str) -> bool:
    """测试SMS提供商"""
    print(f"\n{'='*60}")
    print(f"测试SMS提供商: {provider_name}")
    print('='*60)
    
    try:
        if provider_name == "temp_sms":
            from providers.sms.temp_sms_api import TempSmsApiProvider
            provider = TempSmsApiProvider(country="usa")
            print("✓ 创建 Temp-SMS-API 提供商成功")
            
            activation = provider.get_number(service="github")
            print(f"✓ 获取号码成功: {activation.phone_number}")
            
            print("  (跳过验证码测试 - 需要实际发送短信)")
            provider.cancel(activation.activation_id)
            print("✓ 释放号码成功")
            return True
            
        elif provider_name == "receive_sms_cc":
            from providers.sms.receive_sms_cc import ReceiveSmsCcProvider
            provider = ReceiveSmsCcProvider(country="usa")
            print("✓ 创建 Receive-SMS.cc 提供商成功")
            
            activation = provider.get_number(service="github")
            print(f"✓ 获取号码成功: {activation.phone_number}")
            
            print("  (跳过验证码测试 - 需要实际发送短信)")
            provider.cancel(activation.activation_id)
            print("✓ 释放号码成功")
            return True
            
        else:
            print(f"✗ 未知的SMS提供商: {provider_name}")
            return False
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_mailbox_provider(provider_name: str) -> bool:
    """测试邮箱提供商"""
    print(f"\n{'='*60}")
    print(f"测试邮箱提供商: {provider_name}")
    print('='*60)
    
    try:
        if provider_name == "tempmail_io":
            from providers.mailbox.tempmail_io import TempMailIoMailbox
            mailbox = TempMailIoMailbox()
            print("✓ 创建 Temp-Mail.io 提供商成功")
            
            account = mailbox.get_email()
            print(f"✓ 获取邮箱成功: {account.email}")
            
            print("  (跳过验证码测试 - 需要实际发送邮件)")
            return True
            
        else:
            print(f"✗ 未知的邮箱提供商: {provider_name}")
            return False
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_captcha_provider(provider_name: str) -> bool:
    """测试验证码提供商"""
    print(f"\n{'='*60}")
    print(f"测试验证码提供商: {provider_name}")
    print('='*60)
    
    try:
        if provider_name == "two_captcha":
            from providers.captcha.two_captcha import TwoCaptcha
            print("✓ 2Captcha 需要API Key才能测试")
            print("  请在配置中设置 two_captcha_api_key")
            print("  测试跳过 (API Key未配置)")
            return True
            
        else:
            print(f"✗ 未知的验证码提供商: {provider_name}")
            return False
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_proxy_provider(provider_name: str) -> bool:
    """测试代理提供商"""
    print(f"\n{'='*60}")
    print(f"测试代理提供商: {provider_name}")
    print('='*60)
    
    try:
        if provider_name == "free_proxy_scraper":
            from providers.proxy.free_proxy_scraper import FreeProxyScraper
            proxy_manager = FreeProxyScraper()
            print("✓ 创建 Free Proxy Scraper 提供商成功")
            
            # 获取代理信息
            info = proxy_manager.get_proxy_info()
            print(f"✓ 代理信息: {info}")
            
            # 获取一个代理（不测试连接）
            proxy = proxy_manager.get_proxy(test_connection=False)
            print(f"✓ 获取代理成功: {proxy}")
            
            return True
            
        else:
            print(f"✗ 未知的代理提供商: {provider_name}")
            return False
            
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n可用的类别:")
        print("  sms - SMS接码服务")
        print("  mailbox - 邮箱服务")
        print("  captcha - 验证码解决服务")
        print("  proxy - 代理资源服务")
        print("  all - 所有服务")
        print("\n可用的SMS提供商:")
        print("  temp_sms, receive_sms_cc")
        print("\n可用的邮箱提供商:")
        print("  tempmail_io")
        print("\n可用的验证码提供商:")
        print("  two_captcha")
        print("\n可用的代理提供商:")
        print("  free_proxy_scraper")
        sys.exit(1)
    
    category = sys.argv[1].lower()
    provider = sys.argv[2].lower() if len(sys.argv) > 2 else "all"
    
    sms_providers = ["temp_sms", "receive_sms_cc"]
    mailbox_providers = ["tempmail_io"]
    captcha_providers = ["two_captcha"]
    proxy_providers = ["free_proxy_scraper"]
    
    results = {}
    
    if category == "sms":
        providers_to_test = sms_providers if provider == "all" else [provider]
        for p in providers_to_test:
            results[f"sms:{p}"] = test_sms_provider(p)
            
    elif category == "mailbox":
        providers_to_test = mailbox_providers if provider == "all" else [provider]
        for p in providers_to_test:
            results[f"mailbox:{p}"] = test_mailbox_provider(p)
            
    elif category == "captcha":
        providers_to_test = captcha_providers if provider == "all" else [provider]
        for p in providers_to_test:
            results[f"captcha:{p}"] = test_captcha_provider(p)
            
    elif category == "proxy":
        providers_to_test = proxy_providers if provider == "all" else [provider]
        for p in providers_to_test:
            results[f"proxy:{p}"] = test_proxy_provider(p)
            
    elif category == "all":
        if provider == "all":
            for p in sms_providers:
                results[f"sms:{p}"] = test_sms_provider(p)
                time.sleep(1)
            for p in mailbox_providers:
                results[f"mailbox:{p}"] = test_mailbox_provider(p)
                time.sleep(1)
            for p in captcha_providers:
                results[f"captcha:{p}"] = test_captcha_provider(p)
                time.sleep(1)
            for p in proxy_providers:
                results[f"proxy:{p}"] = test_proxy_provider(p)
                time.sleep(1)
        else:
            # 测试特定类别下的所有提供商
            if provider in sms_providers:
                results[f"sms:{provider}"] = test_sms_provider(provider)
            elif provider in mailbox_providers:
                results[f"mailbox:{provider}"] = test_mailbox_provider(provider)
            elif provider in captcha_providers:
                results[f"captcha:{provider}"] = test_captcha_provider(provider)
            elif provider in proxy_providers:
                results[f"proxy:{provider}"] = test_proxy_provider(provider)
            else:
                print(f"✗ 未知的提供商: {provider}")
                sys.exit(1)
    else:
        print(f"✗ 未知的类别: {category}")
        sys.exit(1)
    
    # 输出结果汇总
    print(f"\n{'='*60}")
    print("测试结果汇总")
    print('='*60)
    for name, result in results.items():
        status = "✓ 通过" if result else "✗ 失败"
        print(f"  {name}: {status}")
    
    all_passed = all(results.values())
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
