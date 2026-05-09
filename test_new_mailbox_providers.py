#!/usr/bin/env python3
"""
测试新添加的免费邮箱服务提供商

使用方法:
    python test_new_mailbox_providers.py <provider_name>
    
参数:
    provider_name: 提供商名称，可选值: onesecmail, tempmail_so, fakemail_net

示例:
    python test_new_mailbox_providers.py onesecmail
    python test_new_mailbox_providers.py tempmail_so
    python test_new_mailbox_providers.py fakemail_net
"""

import sys
import time


def test_onesecmail():
    """测试 1SecMail 提供商"""
    print("=" * 50)
    print("测试 1SecMail 免费临时邮箱服务")
    print("=" * 50)
    
    try:
        from providers.mailbox.onesecmail import OneSecMailMailbox
        
        print("\n[1] 创建邮箱实例...")
        mailbox = OneSecMailMailbox()
        
        print("\n[2] 获取临时邮箱地址...")
        account = mailbox.get_email()
        print(f"✓ 成功创建邮箱: {account.email}")
        print(f"  账户ID: {account.account_id}")
        
        print("\n[3] 获取当前邮件ID集合...")
        current_ids = mailbox.get_current_ids(account)
        print(f"✓ 当前邮件数量: {len(current_ids)}")
        
        print("\n[4] 等待验证码（60秒超时，仅测试）...")
        print("  提示: 您可以使用此邮箱在其他服务注册，然后查看是否能获取验证码")
        try:
            code = mailbox.wait_for_code(
                account, 
                keyword="verification", 
                timeout=60,
                before_ids=current_ids
            )
            print(f"✓ 获取到验证码: {code}")
        except TimeoutError:
            print("  ! 超时未收到验证码（这是正常的，因为没有邮件发送到此邮箱）")
        
        print("\n✓ 1SecMail 测试完成!")
        return True
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_tempmail_so():
    """测试 TempMail.so 提供商"""
    print("=" * 50)
    print("测试 TempMail.so 免费临时邮箱服务")
    print("=" * 50)
    
    try:
        from providers.mailbox.tempmail_so import TempMailSoMailbox
        
        print("\n[1] 创建邮箱实例（免费模式）...")
        mailbox = TempMailSoMailbox()  # 免费模式，不传入API Key
        
        print("\n[2] 获取临时邮箱地址...")
        account = mailbox.get_email()
        print(f"✓ 成功创建邮箱: {account.email}")
        print(f"  账户ID/Token: {account.account_id}")
        
        print("\n[3] 获取当前邮件ID集合...")
        current_ids = mailbox.get_current_ids(account)
        print(f"✓ 当前邮件数量: {len(current_ids)}")
        
        print("\n[4] 等待验证码（60秒超时，仅测试）...")
        print("  提示: 您可以使用此邮箱在其他服务注册，然后查看是否能获取验证码")
        try:
            code = mailbox.wait_for_code(
                account, 
                keyword="verification", 
                timeout=60,
                before_ids=current_ids
            )
            print(f"✓ 获取到验证码: {code}")
        except TimeoutError:
            print("  ! 超时未收到验证码（这是正常的，因为没有邮件发送到此邮箱）")
        
        print("\n✓ TempMail.so 测试完成!")
        return True
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_fakemail_net():
    """测试 FakeMail.net 提供商"""
    print("=" * 50)
    print("测试 FakeMail.net 免费临时邮箱服务")
    print("=" * 50)
    
    try:
        # 检查依赖
        try:
            import bs4
        except ImportError:
            print("\n✗ 缺少依赖: beautifulsoup4")
            print("  请安装: pip install beautifulsoup4")
            return False
        
        from providers.mailbox.fakemail_net import FakeMailNetMailbox
        
        print("\n[1] 创建邮箱实例...")
        mailbox = FakeMailNetMailbox()
        
        print("\n[2] 获取临时邮箱地址...")
        account = mailbox.get_email()
        print(f"✓ 成功创建邮箱: {account.email}")
        print(f"  账户ID: {account.account_id}")
        
        print("\n[3] 获取当前邮件ID集合...")
        current_ids = mailbox.get_current_ids(account)
        print(f"✓ 当前邮件数量: {len(current_ids)}")
        
        print("\n[4] 等待验证码（60秒超时，仅测试）...")
        print("  提示: 您可以使用此邮箱在其他服务注册，然后查看是否能获取验证码")
        try:
            code = mailbox.wait_for_code(
                account, 
                keyword="verification", 
                timeout=60,
                before_ids=current_ids
            )
            print(f"✓ 获取到验证码: {code}")
        except TimeoutError:
            print("  ! 超时未收到验证码（这是正常的，因为没有邮件发送到此邮箱）")
        
        print("\n✓ FakeMail.net 测试完成!")
        return True
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    if len(sys.argv) < 2:
        print(__doc__)
        print("\n可用的提供商:")
        print("  - onesecmail: 1SecMail (https://www.1secmail.com)")
        print("  - tempmail_so: TempMail.so (https://tempmail.so)")
        print("  - fakemail_net: FakeMail.net (https://www.fakemail.net)")
        print("\n运行所有测试:")
        print("  python test_new_mailbox_providers.py all")
        sys.exit(1)
    
    provider = sys.argv[1].lower()
    
    providers = {
        "onesecmail": test_onesecmail,
        "tempmail_so": test_tempmail_so,
        "fakemail_net": test_fakemail_net,
    }
    
    if provider == "all":
        results = {}
        for name, test_func in providers.items():
            results[name] = test_func()
            print("\n" + "=" * 50)
            time.sleep(1)
        
        print("\n" + "=" * 50)
        print("测试结果汇总")
        print("=" * 50)
        for name, result in results.items():
            status = "✓ 通过" if result else "✗ 失败"
            print(f"  {name}: {status}")
        
        all_passed = all(results.values())
        sys.exit(0 if all_passed else 1)
    
    elif provider in providers:
        result = providers[provider]()
        sys.exit(0 if result else 1)
    else:
        print(f"✗ 未知的提供商: {provider}")
        print(f"可用的提供商: {', '.join(providers.keys())}")
        sys.exit(1)


if __name__ == "__main__":
    main()
