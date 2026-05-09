"""
紧急恢复测试 - 验证浏览器是否恢复正常
"""
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def emergency_browser_test():
    """紧急浏览器测试"""
    print("🚨 紧急恢复测试...")
    
    try:
        from camoufox.sync_api import Camoufox
        
        # 使用最原始的配置
        print("🔧 使用原始配置启动浏览器...")
        
        with Camoufox(headless=False) as browser:
            page = browser.new_page()
            print("✅ 浏览器启动成功")
            
            # 访问简单页面
            print("🌐 访问测试页面...")
            page.goto("https://example.com", timeout=15000)
            
            # 检查页面内容
            title = page.title()
            print(f"页面标题: {title}")
            
            if "Example" in title:
                print("✅ 页面正常显示，黑屏问题已解决！")
                time.sleep(2)
                return True
            else:
                print("❌ 页面显示异常")
                return False
                
    except Exception as e:
        print(f"❌ 紧急测试失败: {e}")
        return False

if __name__ == "__main__":
    print("=" * 50)
    print("🚨 紧急浏览器恢复测试")
    print("=" * 50)
    
    success = emergency_browser_test()
    
    if success:
        print("\n🎉 浏览器已恢复正常！")
        print("现在可以重新尝试注册流程")
    else:
        print("\n❌ 浏览器仍有问题")
    
    sys.exit(0 if success else 1)
