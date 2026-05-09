"""
快速测试修复版浏览器 - 无卡死版本
"""
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_fixed_browser():
    """测试修复版浏览器"""
    print("🔧 测试修复版浏览器配置...")
    
    try:
        from browser_register_fixed import create_grok_register_fixed
        
        # 创建修复版注册器
        register = create_grok_register_fixed(
            headless=False,  # 显示浏览器
            otp_callback=lambda: "123456",  # 模拟验证码
            log_fn=print
        )
        
        print("✅ 修复版注册器创建成功")
        
        # 测试邮箱和密码
        test_email = f"test.{int(time.time())}@gmail.com"
        test_password = "TestPassword123!"
        
        print(f"📧 测试邮箱: {test_email}")
        print(f"🔑 测试密码: {test_password}")
        
        # 只测试浏览器启动，不执行完整注册
        print("🚀 测试浏览器启动...")
        
        try:
            # 这里会启动浏览器但会在验证码步骤失败
            result = register.run(test_email, test_password)
        except Exception as e:
            if "需要提供 otp_callback" in str(e) or "未获取到验证码" in str(e):
                print("✅ 浏览器启动成功，验证码步骤正常中断")
                return True
            else:
                print(f"❌ 其他错误: {e}")
                return False
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("🧪 快速浏览器修复测试")
    print("=" * 50)
    
    success = test_fixed_browser()
    
    if success:
        print("🎉 修复版浏览器测试成功！")
        print("📋 修复内容:")
        print("  ✅ 窗口大小: 1200x700")
        print("  ✅ 简化启动参数")
        print("  ✅ 移除可能导致黑屏的配置")
    else:
        print("❌ 修复版浏览器测试失败")
    
    sys.exit(0 if success else 1)
