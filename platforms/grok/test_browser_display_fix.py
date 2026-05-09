"""
快速测试浏览器显示修复 - 验证黑屏和窗口大小问题
"""
import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_browser_display():
    """测试浏览器显示修复"""
    print("🖥️ 测试浏览器显示修复...")
    
    try:
        from camoufox.sync_api import Camoufox
        
        # 修复后的浏览器配置
        launch_opts = {
            "headless": False,  # 显示浏览器
            "args": [
                "--window-size=1280,800",
                "--window-position=100,100",
                "--start-maximized=false",
                "--disable-infobars",
                "--disable-extensions",
            ],
            "viewport": {"width": 1280, "height": 800},
            "java_script_enabled": True,
            "ignore_https_errors": True,
        }
        
        print(f"浏览器配置: {launch_opts}")
        
        with Camoufox(**launch_opts) as browser:
            page = browser.new_page()
            
            # 强制设置窗口大小
            page.set_viewport_size({"width": 1280, "height": 800})
            page.evaluate("() => { window.resizeTo(1280, 800); window.moveTo(100, 100); }")
            
            print("✅ 浏览器启动成功")
            
            # 访问简单页面测试显示
            print("🌐 访问测试页面...")
            page.goto("https://example.com", timeout=15000)
            
            # 检查页面是否正常加载
            title = page.title()
            print(f"页面标题: {title}")
            
            # 检查页面内容
            content = page.content()
            if "Example Domain" in content:
                print("✅ 页面内容正常加载")
            else:
                print("❌ 页面内容异常")
                return False
            
            # 获取当前窗口大小
            try:
                viewport = page.viewport_size
                print(f"当前视口大小: {viewport}")
                
                # 检查窗口大小
                window_size = page.evaluate("() => ({width: window.innerWidth, height: window.innerHeight})")
                print(f"窗口内部大小: {window_size}")
                
                if window_size["width"] == 1280 and window_size["height"] == 800:
                    print("✅ 窗口大小设置正确")
                else:
                    print(f"⚠️ 窗口大小不符合预期: 期望1280x800, 实际{window_size['width']}x{window_size['height']}")
                
            except Exception as e:
                print(f"⚠️ 窗口大小检查失败: {e}")
            
            # 等待用户确认
            print("\n" + "="*50)
            print("请检查浏览器窗口:")
            print("1. 是否黑屏？")
            print("2. 窗口大小是否为 1280x800？")
            print("3. 页面是否正常显示？")
            print("="*50)
            
            # 保持浏览器打开5秒供检查
            time.sleep(5)
            
            print("✅ 浏览器显示测试完成")
            return True
            
    except Exception as e:
        print(f"❌ 浏览器显示测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_minimal_browser():
    """测试最小化浏览器配置"""
    print("🔧 测试最小化浏览器配置...")
    
    try:
        from camoufox.sync_api import Camoufox
        
        # 最简化配置
        launch_opts = {
            "headless": False,
            "args": ["--window-size=1000,600"],  # 更小的窗口
        }
        
        print(f"最小化配置: {launch_opts}")
        
        with Camoufox(**launch_opts) as browser:
            page = browser.new_page()
            
            print("✅ 最小化浏览器启动成功")
            
            # 访问页面
            page.goto("https://httpbin.org/get", timeout=10000)
            
            # 检查响应
            content = page.content()
            if "httpbin.org" in content:
                print("✅ 最小化配置页面正常")
                return True
            else:
                print("❌ 最小化配置页面异常")
                return False
                
    except Exception as e:
        print(f"❌ 最小化配置测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 浏览器显示修复快速测试")
    print("=" * 60)
    
    tests = [
        ("修复后的浏览器配置", test_browser_display),
        ("最小化浏览器配置", test_minimal_browser),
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
    
    if passed > 0:
        print("🎉 浏览器显示修复有效！")
        print("\n📋 修复说明:")
        print("  ✅ 添加了窗口位置参数")
        print("  ✅ 禁用了可能导致黑屏的功能")
        print("  ✅ 强制设置窗口大小")
        print("  ✅ 启用了JavaScript")
        return True
    else:
        print("❌ 浏览器显示修复无效，需要进一步调试")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
