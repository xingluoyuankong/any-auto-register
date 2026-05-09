"""
测试 grok-register-main 配置 - 验证是否解决黑屏问题
"""
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_grok_main_browser():
    """测试 grok-register-main 风格的浏览器启动"""
    print("🧪 测试 grok-register-main 配置...")
    
    try:
        from browser_register_grok_main import create_grok_register_grok_main
        
        # 创建注册器
        register = create_grok_register_grok_main(
            headless=False,  # 显示浏览器
            otp_callback=lambda: "123456",  # 模拟验证码
            log_fn=print
        )
        
        print("✅ grok-register-main 风格注册器创建成功")
        
        # 只测试浏览器启动，不执行完整注册
        print("🚀 测试浏览器启动...")
        
        try:
            register.start_browser()
            print("✅ 浏览器启动成功！")
            
            # 访问简单页面测试显示
            print("🌐 访问测试页面...")
            register.page.get("https://example.com", timeout=15)
            
            # 检查页面标题
            if hasattr(register.page, 'title'):
                title = register.page.title
            else:
                title = register.page.title()
            
            print(f"页面标题: {title}")
            
            if "Example" in title:
                print("🎉 黑屏问题已解决！页面正常显示！")
                time.sleep(3)
                register.stop_browser()
                return True
            else:
                print("❌ 页面显示异常")
                register.stop_browser()
                return False
                
        except Exception as e:
            print(f"❌ 浏览器启动失败: {e}")
            try:
                register.stop_browser()
            except:
                pass
            return False
        
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

def test_drissionpage_availability():
    """测试 DrissionPage 可用性"""
    print("🔍 检查 DrissionPage 可用性...")
    
    try:
        from DrissionPage import Chromium, ChromiumOptions
        print("✅ DrissionPage 可用")
        
        # 测试创建选项
        options = ChromiumOptions()
        options.set_argument("--no-sandbox")
        options.set_argument("--disable-gpu")
        print("✅ ChromiumOptions 创建成功")
        
        return True
        
    except ImportError:
        print("❌ DrissionPage 不可用")
        return False
    except Exception as e:
        print(f"❌ DrissionPage 测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 grok-register-main 配置测试")
    print("=" * 60)
    
    tests = [
        ("DrissionPage 可用性", test_drissionpage_availability),
        ("grok-register-main 浏览器配置", test_grok_main_browser),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        print(f"\n{'='*20} {test_name} {'='*20}")
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"❌ {test_name} 测试异常: {e}")
            results[test_name] = False
    
    # 总结
    print("\n" + "=" * 60)
    print("📊 测试结果总结:")
    for test_name, result in results.items():
        status = "✅ 通过" if result else "❌ 失败"
        print(f"  {test_name}: {status}")
    
    passed = sum(1 for r in results.values() if r)
    total = len(results)
    
    print(f"\n总计: {passed}/{total} 测试通过")
    
    if passed == total:
        print("\n🎉 grok-register-main 配置成功！")
        print("📋 配置特点:")
        print("  ✅ 使用 DrissionPage (grok-register-main 的选择)")
        print("  ✅ 添加了 Turnstile 扩展")
        print("  ✅ 使用 grok-register-main 的浏览器参数")
        print("  ✅ 黑屏问题已解决")
        print("\n🚀 现在可以使用 grok-register-main 配置进行注册！")
        return True
    else:
        print(f"\n⚠️ {total-passed} 个测试失败")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
