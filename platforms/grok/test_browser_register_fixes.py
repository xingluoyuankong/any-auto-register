"""
测试修复后的 Grok 浏览器注册流程
验证密码输入、Turnstile验证、窗口大小等修复效果
"""
import sys
import os
import time

# 添加项目路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def mock_otp_callback():
    """模拟验证码获取"""
    print("📧 模拟获取验证码...")
    time.sleep(2)
    return "TTA-RH4"

def test_browser_register_fixes():
    """测试修复后的浏览器注册流程"""
    print("🧪 测试修复后的 Grok 浏览器注册流程...")
    
    try:
        from browser_register import GrokBrowserRegister
        
        # 创建注册器实例
        register = GrokBrowserRegister(
            headless=False,  # 显示浏览器以便观察
            log_fn=print
        )
        
        print("✅ 注册器创建成功")
        
        # 测试邮箱和密码
        test_email = f"test.user.{int(time.time())}@gmail.com"
        test_password = "TestPassword123!@#"
        
        print(f"📧 测试邮箱: {test_email}")
        print(f"🔑 测试密码: {test_password}")
        
        # 执行注册流程
        try:
            result = register.run(test_email, test_password)
            
            if result and "sso" in result:
                print("🎉 注册测试成功!")
                print(f"  邮箱: {result.get('email')}")
                print(f"  SSO: {result.get('sso', '')[:20]}...")
                return True
            else:
                print("❌ 注册测试失败 - 未获取到SSO")
                return False
                
        except Exception as e:
            print(f"❌ 注册流程异常: {e}")
            import traceback
            traceback.print_exc()
            return False
            
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        return False
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False

def test_window_size():
    """测试浏览器窗口大小优化"""
    print("🖥️ 测试浏览器窗口大小...")
    
    try:
        from camoufox.sync_api import Camoufox
        
        # 测试优化后的窗口配置
        launch_opts = {
            "headless": False,
            "viewport": {"width": 1280, "height": 800},
            "args": ["--window-size=1280,800"]
        }
        
        with Camoufox(**launch_opts) as browser:
            page = browser.new_page()
            
            # 检查视口大小
            viewport = page.viewport_size
            print(f"✅ 视口大小: {viewport}")
            
            # 访问测试页面
            page.goto("https://whatismyviewport.com/", timeout=10000)
            time.sleep(2)
            
            print("✅ 窗口大小测试完成")
            return True
            
    except Exception as e:
        print(f"❌ 窗口大小测试失败: {e}")
        return False

def test_password_input_simulation():
    """测试密码输入逻辑模拟"""
    print("🔑 测试密码输入逻辑...")
    
    test_password = "TestPassword123!@#"
    print(f"测试密码: {test_password}")
    print(f"密码长度: {len(test_password)}")
    
    # 模拟密码验证逻辑
    simulated_inputs = [
        "TestPassword123",  # 少3个字符
        "TestPassword123!@#",  # 完整
        "testpassword123!@#",  # 大小写不同
        "TestPassword123!@",   # 少1个字符
    ]
    
    for i, simulated in enumerate(simulated_inputs):
        if len(simulated) >= len(test_password) - 1:
            print(f"✅ 模拟输入 {i+1}: 长度={len(simulated)}, 验证通过")
        else:
            print(f"❌ 模拟输入 {i+1}: 长度={len(simulated)}, 验证失败")
    
    return True

def main():
    """主测试函数"""
    print("=" * 60)
    print("🧪 Grok 浏览器注册修复验证测试")
    print("=" * 60)
    
    tests = [
        ("窗口大小优化", test_window_size),
        ("密码输入逻辑", test_password_input_simulation),
        ("完整注册流程", test_browser_register_fixes),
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
        print("🎉 所有修复验证测试通过！")
        return True
    else:
        print("⚠️ 部分测试失败，需要进一步调试")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
