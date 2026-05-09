#!/usr/bin/env python3
"""
修复JavaScript重度网站的注册流程分析
使用模拟浏览器来处理动态内容
"""
import json
import time
from datetime import datetime


def create_selenium_based_solution():
    """创建基于Selenium的解决方案"""
    print("🔧 创建基于Selenium的解决方案")
    print("=" * 60)
    
    solution_code = '''
# 安装依赖: pip install selenium webdriver-manager
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
import time
import json

class JSHeavySiteRegister:
    """处理JavaScript重度网站的注册"""
    
    def __init__(self):
        self.driver = None
        self.setup_driver()
    
    def setup_driver(self):
        """设置Chrome驱动"""
        options = Options()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-gpu')
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
        
        # 使用webdriver-manager自动管理驱动
        from selenium.webdriver.chrome.service import Service
        service = Service(ChromeDriverManager().install())
        
        self.driver = webdriver.Chrome(service=service, options=options)
    
    def analyze_cerebras(self):
        """分析Cerebras注册流程"""
        print("🔍 分析Cerebras...")
        
        try:
            self.driver.get("https://cloud.cerebras.ai")
            time.sleep(5)  # 等待JavaScript加载
            
            # 查找注册相关的元素
            signup_selectors = [
                "button[contains(text(), 'Sign up')]",
                "a[contains(text(), 'Sign up')]",
                "button[contains(text(), 'Register')]",
                "a[contains(text(), 'Register')]",
                "[data-testid='signup']",
                "[data-cy='signup']",
                ".signup-button",
                "#signup"
            ]
            
            found_elements = []
            
            for selector in signup_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements:
                        found_elements.extend([(selector, elem.text) for elem in elements])
                except:
                    pass
            
            print(f"找到的注册元素: {found_elements}")
            
            # 查找动态加载的内容
            page_source = self.driver.page_source
            
            if "stytch" in page_source.lower():
                print("✅ 发现Stytch集成")
            
            if "signup" in page_source.lower() or "register" in page_source.lower():
                print("✅ 页面包含注册功能")
            
            return {
                "elements": found_elements,
                "has_stytch": "stytch" in page_source.lower(),
                "has_signup": "signup" in page_source.lower()
            }
            
        except Exception as e:
            print(f"❌ 分析失败: {e}")
            return None
    
    def analyze_tavily(self):
        """分析Tavily注册流程"""
        print("🔍 分析Tavily...")
        
        try:
            self.driver.get("https://app.tavily.com")
            time.sleep(5)
            
            # 查找OAuth相关元素
            oauth_selectors = [
                "button[contains(text(), 'Sign up')]",
                "a[contains(text(), 'Sign up')]",
                "[data-testid='signup']",
                ".auth0-button",
                "#signup-button"
            ]
            
            found_elements = []
            
            for selector in oauth_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements:
                        found_elements.extend([(selector, elem.text) for elem in elements])
                except:
                    pass
            
            # 检查重定向
            current_url = self.driver.current_url
            print(f"当前URL: {current_url}")
            
            if "auth0.com" in current_url:
                print("✅ 重定向到Auth0")
            
            return {
                "elements": found_elements,
                "current_url": current_url,
                "redirected_to_auth0": "auth0.com" in current_url
            }
            
        except Exception as e:
            print(f"❌ 分析失败: {e}")
            return None
    
    def analyze_cursor(self):
        """分析Cursor注册流程"""
        print("🔍 分析Cursor...")
        
        try:
            self.driver.get("https://cursor.sh")
            time.sleep(5)
            
            # 查找注册元素
            signup_selectors = [
                "button[contains(text(), 'Sign up')]",
                "a[contains(text(), 'Sign up')]",
                "button[contains(text(), 'Get started')]",
                ".signup-btn",
                "[data-testid='signup']"
            ]
            
            found_elements = []
            
            for selector in signup_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements:
                        found_elements.extend([(selector, elem.text) for elem in elements])
                except:
                    pass
            
            return {
                "elements": found_elements
            }
            
        except Exception as e:
            print(f"❌ 分析失败: {e}")
            return None
    
    def close(self):
        """关闭浏览器"""
        if self.driver:
            self.driver.quit()


# 使用示例
def test_js_heavy_sites():
    """测试JavaScript重度网站"""
    analyzer = JSHeavySiteRegister()
    
    try:
        # 分析各平台
        cerebras_result = analyzer.analyze_cerebras()
        tavily_result = analyzer.analyze_tavily()
        cursor_result = analyzer.analyze_cursor()
        
        print("\\n📊 分析结果:")
        print(f"Cerebras: {cerebras_result}")
        print(f"Tavily: {tavily_result}")
        print(f"Cursor: {cursor_result}")
        
    finally:
        analyzer.close()


if __name__ == "__main__":
    test_js_heavy_sites()
'''
    
    print("✅ 创建了基于Selenium的解决方案")
    print("📝 这个解决方案可以:")
    print("  - 处理JavaScript动态内容")
    print("  - 模拟真实浏览器行为")
    print("  - 等待页面加载完成")
    print("  - 查找动态生成的注册元素")
    
    # 保存解决方案
    with open("selenium_based_solution.py", "w", encoding="utf-8") as f:
        f.write(solution_code)
    
    print("💾 解决方案已保存到: selenium_based_solution.py")
    
    return solution_code


def create_playwright_based_solution():
    """创建基于Playwright的解决方案"""
    print("\n🔧 创建基于Playwright的解决方案")
    print("=" * 60)
    
    solution_code = '''
# 安装依赖: pip install playwright
# 运行: playwright install
from playwright.sync_api import sync_playwright
import time
import json

class PlaywrightSiteRegister:
    """使用Playwright处理JavaScript重度网站"""
    
    def __init__(self):
        self.browser = None
        self.page = None
    
    def setup(self):
        """设置Playwright"""
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(headless=False)
        self.page = self.browser.new_page()
        
        # 设置用户代理
        self.page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
    
    def analyze_site(self, url, site_name):
        """分析网站"""
        print(f"🔍 分析 {site_name}: {url}")
        
        try:
            # 访问网站
            self.page.goto(url, wait_until="networkidle")
            
            # 等待JavaScript加载
            time.sleep(3)
            
            # 查找注册相关元素
            signup_texts = ["Sign up", "Register", "Get started", "Join", "Create account"]
            
            found_elements = []
            
            for text in signup_texts:
                try:
                    elements = self.page.get_by_text(text).all()
                    for elem in elements:
                        found_elements.append({
                            "text": text,
                            "tag": elem.tag_name,
                            "visible": elem.is_visible()
                        })
                except:
                    pass
            
            # 检查页面内容
            content = self.page.content()
            
            # 查找特定的集成
            integrations = {
                "stytch": "stytch" in content.lower(),
                "auth0": "auth0.com" in content.lower(),
                "oauth": "oauth" in content.lower(),
                "firebase": "firebase" in content.lower()
            }
            
            # 检查当前URL变化
            current_url = self.page.url
            
            result = {
                "site": site_name,
                "found_elements": found_elements,
                "integrations": integrations,
                "current_url": current_url,
                "url_changed": current_url != url
            }
            
            print(f"  找到元素: {len(found_elements)}")
            print(f"  集成: {integrations}")
            print(f"  URL变化: {current_url != url}")
            
            return result
            
        except Exception as e:
            print(f"  ❌ 分析失败: {e}")
            return None
    
    def close(self):
        """关闭浏览器"""
        if self.browser:
            self.browser.close()
        if self.playwright:
            self.playwright.stop()


def test_with_playwright():
    """使用Playwright测试"""
    analyzer = PlaywrightSiteRegister()
    
    try:
        analyzer.setup()
        
        sites = [
            ("https://cloud.cerebras.ai", "Cerebras"),
            ("https://app.tavily.com", "Tavily"),
            ("https://cursor.sh", "Cursor"),
            ("https://windsurf.ai", "Windsurf")
        ]
        
        results = []
        
        for url, name in sites:
            result = analyzer.analyze_site(url, name)
            if result:
                results.append(result)
        
        print("\\n📊 完整分析结果:")
        for result in results:
            print(f"\\n{result['site']}:")
            print(f"  元素: {result['found_elements']}")
            print(f"  集成: {result['integrations']}")
            print(f"  URL: {result['current_url']}")
    
    finally:
        analyzer.close()


if __name__ == "__main__":
    test_with_playwright()
'''
    
    print("✅ 创建了基于Playwright的解决方案")
    print("📝 这个解决方案可以:")
    print("  - 更好的JavaScript处理")
    print("  - 等待网络空闲")
    print("  - 更精确的元素查找")
    print("  - 更好的错误处理")
    
    # 保存解决方案
    with open("playwright_based_solution.py", "w", encoding="utf-8") as f:
        f.write(solution_code)
    
    print("💾 解决方案已保存到: playwright_based_solution.py")
    
    return solution_code


def main():
    """主函数"""
    print("🎯 JavaScript重度网站修复方案")
    print("=" * 80)
    print("📋 问题诊断: 网站使用JavaScript动态加载注册功能")
    print("📋 解决方案: 使用浏览器自动化工具处理动态内容")
    print("=" * 80)
    
    # 创建Selenium解决方案
    selenium_code = create_selenium_based_solution()
    
    # 创建Playwright解决方案
    playwright_code = create_playwright_based_solution()
    
    print(f"\n🎯 修复方案总结:")
    print("=" * 80)
    print("✅ 问题确认: 网站确实可访问，但注册功能是JavaScript动态加载的")
    print("✅ 解决方案1: 使用Selenium处理动态内容")
    print("✅ 解决方案2: 使用Playwright处理动态内容")
    print("✅ 优势: 可以模拟真实用户交互，等待动态内容加载")
    print("✅ 下一步: 选择一个方案实施并测试")
    
    print(f"\n💡 推荐行动:")
    print("1. 安装依赖: pip install selenium webdriver-manager")
    print("2. 或安装: pip install playwright && playwright install")
    print("3. 运行相应的测试脚本")
    print("4. 根据结果更新注册流程代码")
    
    return 0


if __name__ == "__main__":
    exit(main())
