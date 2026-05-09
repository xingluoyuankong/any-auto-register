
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
        
        print("\n📊 分析结果:")
        print(f"Cerebras: {cerebras_result}")
        print(f"Tavily: {tavily_result}")
        print(f"Cursor: {cursor_result}")
        
    finally:
        analyzer.close()


if __name__ == "__main__":
    test_js_heavy_sites()
