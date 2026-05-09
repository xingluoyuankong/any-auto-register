#!/usr/bin/env python3
"""
测试免费SMS验证服务提供商

使用方法:
    python test_free_sms_providers.py <provider_name>
    
参数:
    provider_name: 提供商名称，可选值: free_otp, free_sms_scraper, all

示例:
    python test_free_sms_providers.py free_otp
    python test_free_sms_providers.py free_sms_scraper
    python test_free_sms_providers.py all
"""

import sys
import time


def test_free_otp():
    """测试 Shelex Free OTP API 提供商"""
    print("=" * 60)
    print("测试 Shelex Free OTP API 免费SMS服务")
    print("=" * 60)
    print("支持的数据源: quackr.io, receive-sms-free.cc, anonymsms.com")
    print("              smstome.com, receivesms.co, receiveasmsonline.com")
    print("              receive-smss-online.com")
    print("=" * 60)
    
    try:
        from providers.sms.free_otp import FreeOtpProvider
        
        print("\n[1] 创建 Free OTP 提供商实例...")
        provider = FreeOtpProvider(
            country="USA",
            source="quackr.io"
        )
        
        print("\n[2] 获取可用的国家列表...")
        try:
            countries = provider.get_countries()
            print(f"✓ 支持的国家: {', '.join(countries[:10])}...")
        except Exception as e:
            print(f"! 获取国家列表失败: {e}")
        
        print("\n[3] 获取临时电话号码...")
        try:
            activation = provider.get_number(service="openai")
            print(f"✓ 成功获取号码: {activation.phone_number}")
            print(f"  国家: {activation.country}")
            print(f"  来源: {activation.metadata.get('source', 'unknown')}")
            print(f"  激活ID: {activation.activation_id}")
        except Exception as e:
            print(f"✗ 获取号码失败: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        print("\n[4] 等待验证码（60秒超时，仅测试）...")
        print("  ⚠️ 提示: 这是公共号码，任何人都可以看到短信")
        print("  提示: 您可以使用此号码在其他服务注册，然后查看是否能获取验证码")
        try:
            code = provider.get_code(activation.activation_id, timeout=60)
            print(f"✓ 获取到验证码: {code}")
        except TimeoutError:
            print("  ! 超时未收到验证码（这是正常的，因为没有短信发送到该号码）")
        except Exception as e:
            print(f"! 获取验证码出错: {e}")
        
        print("\n[5] 释放号码...")
        provider.cancel(activation.activation_id)
        print("✓ 号码已释放")
        
        print("\n✓ Free OTP 提供商测试完成!")
        return True
        
    except Exception as e:
        print(f"\n✗ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_free_sms_scraper():
    """测试 Web Scraper SMS 提供商"""
    print("=" * 60)
    print("测试 Free SMS Scraper 提供商")
    print("=" * 60)
    print("支持的网站: smstome.com")
    print("=" * 60)
    
    try:
        # 检查依赖
        try:
            import bs4
        except ImportError:
            print("\n✗ 缺少依赖: beautifulsoup4")
            print("  请安装: pip install beautifulsoup4")
            return False
        
        from providers.sms.free_sms_scraper import FreeSmsScraperProvider
        
        print("\n[1] 创建 SMS Scraper 提供商实例...")
        provider = FreeSmsScraperProvider(
            site="smstome.com",
            country="usa"
        )
        
        print("\n[2] 获取临时电话号码...")
        try:
            activation = provider.get_number(service="openai")
            print(f"✓ 成功获取号码: {activation.phone_number}")
            print(f"  国家: {activation.country}")
            print(f"  详情页: {activation.metadata.get('number_url', 'unknown')}")
        except Exception as e:
            print(f"✗ 获取号码失败: {e}")
            import traceback
            traceback.print_exc()
            return False
        
        print("\n[3] 等待验证码（60秒超时，仅测试）...")
        print("  ⚠️ 提示: 这是公共号码，任何人都可以看到短信")
        try:
            code = provider.get_code(activation.activation_id, timeout=60)
            print(f"✓ 获取到验证码: {code}")
        except TimeoutError:
            print("  ! 超时未收到验证码（这是正常的，因为没有短信发送到该号码）")
        except Exception as e:
            print(f"! 获取验证码出错: {e}")
        
        print("\n[4] 释放号码...")
        provider.cancel(activation.activation_id)
        print("✓ 号码已释放")
        
        print("\n✓ Free SMS Scraper 提供商测试完成!")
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
        print("  - free_otp: Shelex Free OTP API (推荐)")
        print("              支持多个数据源: quackr.io, smstome.com 等")
        print("  - free_sms_scraper: Web爬取方式")
        print("                    支持 smstome.com")
        print("\n运行所有测试:")
        print("  python test_free_sms_providers.py all")
        sys.exit(1)
    
    provider = sys.argv[1].lower()
    
    providers = {
        "free_otp": test_free_otp,
        "free_sms_scraper": test_free_sms_scraper,
    }
    
    if provider == "all":
        results = {}
        for name, test_func in providers.items():
            results[name] = test_func()
            print("\n" + "=" * 60)
            time.sleep(2)  # 避免请求过快
        
        print("\n" + "=" * 60)
        print("测试结果汇总")
        print("=" * 60)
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
