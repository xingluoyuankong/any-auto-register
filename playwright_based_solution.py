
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
        
        print("\n📊 完整分析结果:")
        for result in results:
            print(f"\n{result['site']}:")
            print(f"  元素: {result['found_elements']}")
            print(f"  集成: {result['integrations']}")
            print(f"  URL: {result['current_url']}")
    
    finally:
        analyzer.close()


if __name__ == "__main__":
    test_with_playwright()
