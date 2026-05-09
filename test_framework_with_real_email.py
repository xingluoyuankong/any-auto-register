#!/usr/bin/env python3
"""
使用真实邮箱验证框架
测试框架的核心功能是否正常
"""
import os
import sys

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from unified_registration_framework import UnifiedRegistrationFramework


def test_with_real_email():
    """使用真实邮箱测试框架"""
    print("🎯 使用真实邮箱验证框架")
    print("=" * 50)
    
    framework = UnifiedRegistrationFramework("optimized_config.json")
    
    # 手动设置真实邮箱
    real_email = input("请输入您的真实邮箱: ").strip()
    
    if "@" not in real_email or "." not in real_email:
        print("❌ 邮箱格式错误")
        return False
    
    try:
        # 启动浏览器
        browser, page = framework.browser_framework.start_browser()
        
        # 访问注册页面
        print("🔄 访问Grok注册页面...")
        if hasattr(page, 'get'):
            page.get("https://accounts.x.ai/sign-up?redirect=grok-com")
        else:
            page.get("https://accounts.x.ai/sign-up?redirect=grok-com")
        
        import time
        time.sleep(5)
        
        # 检查邮箱表单
        has_email = framework.browser_framework.check_email_form()
        print(f"邮箱表单检测: {'✅' if has_email else '❌'}")
        
        if has_email:
            # 填写真实邮箱
            print(f"🔄 填写真实邮箱: {real_email}")
            success = framework.browser_framework.fill_email_input(real_email)
            print(f"邮箱填写: {'✅' if success else '❌'}")
            
            if success:
                # 处理Turnstile
                print("🔄 处理Turnstile验证...")
                framework._handle_turnstile(page)
                
                # 提交表单
                print("🔄 提交注册表单...")
                submitted = framework.browser_framework.click_submit_button()
                print(f"表单提交: {'✅' if submitted else '❌'}")
                
                if submitted:
                    print("⏳ 等待验证码页面...")
                    time.sleep(10)
                    
                    # 检查验证码表单
                    has_verify = framework.browser_framework.check_verify_form()
                    print(f"验证码表单检测: {'✅' if has_verify else '❌'}")
                    
                    if has_verify:
                        print("✅ 成功进入验证码页面!")
                        print("📧 请检查您的邮箱获取验证码")
                        
                        # 手动输入验证码测试
                        code = input("请输入收到的验证码: ").strip()
                        
                        if code:
                            print(f"🔄 填写验证码: {code}")
                            filled = framework._fill_verification_code(page, code)
                            print(f"验证码填写: {'✅' if filled else '❌'}")
                            
                            if filled:
                                print("⏳ 等待注册完成...")
                                time.sleep(5)
                                
                                # 获取结果
                                cookies = framework._get_cookies(page)
                                token = framework._extract_token(cookies)
                                
                                print(f"✅ 框架验证成功!")
                                print(f"  邮箱: {real_email}")
                                print(f"  Token: {token}")
                                print(f"  Cookies数量: {len(cookies)}")
                                
                                return True
        
        print("❌ 框架验证失败")
        return False
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False
    
    finally:
        framework.browser_framework.stop_browser()


def test_browser_capabilities():
    """测试浏览器能力"""
    print("🎯 测试浏览器能力")
    print("=" * 50)
    
    framework = UnifiedRegistrationFramework("optimized_config.json")
    
    try:
        browser, page = framework.browser_framework.start_browser()
        
        # 测试访问不同网站
        test_sites = [
            "https://httpbin.org/user-agent",
            "https://accounts.x.ai/sign-up",
            "https://example.com"
        ]
        
        for site in test_sites:
            print(f"🔄 测试访问: {site}")
            try:
                if hasattr(page, 'get'):
                    page.get(site)
                else:
                    page.get(site)
                
                import time
                time.sleep(3)
                
                # 获取页面标题
                title = framework.browser_framework.run_js("return document.title")
                print(f"  标题: {title}")
                
                # 获取User-Agent
                ua = framework.browser_framework.run_js("return navigator.userAgent")
                print(f"  User-Agent: {ua[:50]}...")
                
                print("  ✅ 访问成功")
                
            except Exception as e:
                print(f"  ❌ 访问失败: {e}")
        
        print("✅ 浏览器能力测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 浏览器测试失败: {e}")
        return False
    
    finally:
        framework.browser_framework.stop_browser()


def main():
    """主函数"""
    print("🎯 验证优化框架")
    print("=" * 60)
    
    while True:
        print("\n📋 选择测试:")
        print("1. 浏览器能力测试")
        print("2. 真实邮箱注册测试")
        print("0. 退出")
        
        choice = input("\n请选择 (0-2): ").strip()
        
        if choice == "0":
            break
        elif choice == "1":
            test_browser_capabilities()
        elif choice == "2":
            test_with_real_email()
        else:
            print("❌ 无效选择")
    
    print("🎯 验证完成")


if __name__ == "__main__":
    main()
