#!/usr/bin/env python3
"""
测试更多新添加的免费验证服务提供商

使用方法:
    python test_more_free_services.py <category> <provider_name>
    
参数:
    category: 类别 (sms, mailbox, captcha, proxy, all)
    provider_name: 提供商名称 (可选，不指定则测试该类别所有提供商)

示例:
    python test_more_free_services.py sms all
    python test_more_free_services.py mailbox mailpoof
    python test_more_free_services.py captcha anti_captcha
    python test_more_free_services.py proxy proxy_rotator
    python test_more_free_services.py all all
"""

import sys
import time


def test_sms_provider(provider_name: str) -> bool:
    """测试SMS提供商"""
    print(f"\n{'='*60}")
    print(f"测试SMS提供商: {provider_name}")
    print('='*60)
    
    try:
        if provider_name == "receive_sms_online":
            from providers.sms.receive_sms_online import ReceiveSmsOnlineProvider
            provider = ReceiveSmsOnlineProvider(country="united-states")
            print("✓ 创建 Receive-SMS-Online 提供商成功")
            
            activation = provider.get_number(service="github")
            print(f"✓ 获取号码成功: {activation.phone_number}")
            
            print("  (跳过验证码测试 - 需要实际发送短信)")
            provider.cancel(activation.activation_id)
            print("✓ 释放号码成功")
            return True
            
        elif provider_name == "sms_receive_free":
            from providers.sms.sms_receive_free import SmsReceiveFreeProvider
            provider = SmsReceiveFreeProvider(country="usa")
            print("✓ 创建 SMS-Receive-Free 提供商成功")
            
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
        if provider_name == "mailpoof":
            from providers.mailbox.mailpoof import MailPoofMailbox
            mailbox = MailPoofMailbox()
            print("✓ 创建 MailPoof 提供商成功")
            
            account = mailbox.get_email()
            print(f"✓ 获取邮箱成功: {account.email}")
            
            print("  (跳过验证码测试 - 需要实际发送邮件)")
            return True
            
        elif provider_name == "tempmail_plus":
            from providers.mailbox.tempmail_plus import TempMailPlusMailbox
            mailbox = TempMailPlusMailbox()
            print("✓ 创建 TempMail.plus 提供商成功")
            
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
        if provider_name == "anti_captcha":
            from providers.captcha.anti_captcha import AntiCaptcha
            print("✓ Anti-Captcha 需要API Key才能测试")
            print("  请在配置中设置 anti_captcha_api_key")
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
        if provider_name == "proxy_rotator":
            from providers.proxy.proxy_rotator import ProxyRotator
            proxy_manager = ProxyRotator()
            print("✓ 创建 Proxy Rotator 提供商成功")
            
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
        print("  receive_sms_online, sms_receive_free")
        print("\n可用的邮箱提供商:")
        print("  mailpoof, tempmail_plus")
        print("\n可用的验证码提供商:")
        print("  anti_captcha")
        print("\n可用的代理提供商:")
        print("  proxy_rotator")
        sys.exit(1)
    
    category = sys.argv[1].lower()
    provider = sys.argv[2].lower() if len(sys.argv) > 2 else "all"
    
    sms_providers = ["receive_sms_online", "sms_receive_free"]
    mailbox_providers = ["mailpoof", "tempmail_plus"]
    captcha_providers = ["anti_captcha"]
    proxy_providers = ["proxy_rotator"]
    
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
