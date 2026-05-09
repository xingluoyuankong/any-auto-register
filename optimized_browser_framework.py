#!/usr/bin/env python3
"""
优化的浏览器注册框架
基于grok-register-main的核心技术
"""
import os
import sys
import time
import random
import json
import tempfile
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRSSIONPAGE_AVAILABLE = True
except ImportError:
    DRSSIONPAGE_AVAILABLE = False
    print("警告: DrissionPage 不可用，将使用 Selenium")

try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

try:
    import undetected_chromedriver as uc
    UNDETECTED_CHROME_AVAILABLE = True
except ImportError:
    UNDETECTED_CHROME_AVAILABLE = False


@dataclass
class BrowserProfile:
    """浏览器配置文件"""
    major: int
    impersonate: str
    build: int
    patch_range: Tuple[int, int]
    sec_ch_ua: str


class OptimizedBrowserFramework:
    """优化的浏览器框架"""
    
    # Chrome 配置文件 (来自 grok-register-main)
    CHROME_PROFILES = [
        {
            "major": 131, "impersonate": "chrome131",
            "build": 6778, "patch_range": (69, 205),
            "sec_ch_ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
        },
        {
            "major": 133, "impersonate": "chrome133a",
            "build": 6943, "patch_range": (33, 153),
            "sec_ch_ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
        },
        {
            "major": 136, "impersonate": "chrome136",
            "build": 7103, "patch_range": (48, 175),
            "sec_ch_ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
        },
    ]
    
    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_config(config_path)
        self.browser = None
        self.page = None
        self.temp_dir = None
        self.debug_port = None
        
    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """加载配置"""
        if config_path and Path(config_path).exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}
    
    def get_random_chrome_profile(self) -> BrowserProfile:
        """获取随机Chrome配置"""
        profile_data = random.choice(self.CHROME_PROFILES)
        return BrowserProfile(
            major=profile_data["major"],
            impersonate=profile_data["impersonate"],
            build=profile_data["build"],
            patch_range=profile_data["patch_range"],
            sec_ch_ua=profile_data["sec_ch_ua"]
        )
    
    def create_browser_options(self) -> ChromiumOptions:
        """创建浏览器选项 (基于 grok-register-main)"""
        options = ChromiumOptions()
        
        # 基础反检测选项
        options.set_argument("--no-sandbox")
        options.set_argument("--disable-gpu")
        options.set_argument("--disable-dev-shm-usage")
        options.set_argument("--disable-software-rasterizer")
        options.set_argument("--disable-background-networking")
        options.set_argument("--disable-default-apps")
        options.set_argument("--disable-renderer-backgrounding")
        options.set_argument("--disable-popup-blocking")
        options.set_timeouts(base=1)
        
        # 添加Turnstile扩展
        extension_path = self._get_turnstile_extension()
        if extension_path and Path(extension_path).exists():
            options.add_extension(extension_path)
        
        # 设置代理
        proxy = self.config.get("proxy") or self.config.get("browser_proxy")
        if proxy:
            options.set_proxy(proxy)
        
        return options
    
    def _get_turnstile_extension(self) -> Optional[str]:
        """获取Turnstile扩展路径"""
        # 尝试从grok-register-main复制
        grok_register_path = Path("E:/API管理工具/grok-register-main/turnstilePatch")
        if grok_register_path.exists():
            return str(grok_register_path)
        
        # 创建本地扩展
        local_extension = Path(__file__).parent / "turnstilePatch"
        if not local_extension.exists():
            self._create_turnstile_extension(local_extension)
        
        return str(local_extension) if local_extension.exists() else None
    
    def _create_turnstile_extension(self, path: Path):
        """创建Turnstile扩展"""
        path.mkdir(parents=True, exist_ok=True)
        
        # manifest.json
        manifest = {
            "manifest_version": 3,
            "name": "Turnstile Patcher",
            "version": "2.1",
            "content_scripts": [
                {
                    "js": ["./script.js"],
                    "matches": ["<all_urls>"],
                    "run_at": "document_start",
                    "all_frames": True,
                    "world": "MAIN"
                }
            ]
        }
        
        with open(path / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        
        # script.js
        script = """function getRandomInt(min, max) {
    return Math.floor(Math.random() * (max - min + 1)) + min;
}

let screenX = getRandomInt(800, 1200);
let screenY = getRandomInt(400, 600);

Object.defineProperty(MouseEvent.prototype, 'screenX', { value: screenX });
Object.defineProperty(MouseEvent.prototype, 'screenY', { value: screenY });
"""
        
        with open(path / "script.js", "w", encoding="utf-8") as f:
            f.write(script)
    
    def start_browser(self, use_drissionpage: bool = True) -> Tuple[Any, Any]:
        """启动浏览器"""
        if use_drissionpage and DRSSIONPAGE_AVAILABLE:
            return self._start_drissionpage_browser()
        elif UNDETECTED_CHROME_AVAILABLE:
            return self._start_undetected_chrome()
        else:
            return self._start_selenium_browser()
    
    def _start_drissionpage_browser(self) -> Tuple[Any, Any]:
        """启动DrissionPage浏览器"""
        print("🔄 使用 DrissionPage 启动浏览器...")
        
        # 创建临时目录
        self.temp_dir = tempfile.mkdtemp(prefix="chrome_optimized_")
        
        # 获取浏览器选项
        options = self.create_browser_options()
        
        # 设置用户数据路径
        options.set_user_data_path(self.temp_dir)
        
        # 分配调试端口
        self.debug_port = self._allocate_debug_port()
        options.set_local_port(self.debug_port)
        
        # 设置浏览器路径
        browser_path = self._detect_browser_path()
        if browser_path:
            options.set_browser_path(browser_path)
        
        # 启动浏览器
        self.browser = Chromium(options)
        tabs = self.browser.get_tabs()
        self.page = tabs[-1] if tabs else self.browser.new_tab()
        
        print(f"✅ DrissionPage 浏览器已启动 (端口: {self.debug_port})")
        return self.browser, self.page
    
    def _start_undetected_chrome(self) -> Tuple[Any, Any]:
        """启动undetected-chromedriver"""
        print("🔄 使用 undetected-chromedriver 启动浏览器...")
        
        options = uc.ChromeOptions()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        
        # 添加Turnstile扩展
        extension_path = self._get_turnstile_extension()
        if extension_path:
            options.add_argument(f'--load-extension={extension_path}')
        
        self.browser = uc.Chrome(options=options)
        self.page = self.browser
        
        print("✅ undetected-chromedriver 浏览器已启动")
        return self.browser, self.page
    
    def _start_selenium_browser(self) -> Tuple[Any, Any]:
        """启动Selenium浏览器"""
        print("🔄 使用 Selenium 启动浏览器...")
        
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.chrome.options import Options
        
        options = Options()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 添加Turnstile扩展
        extension_path = self._get_turnstile_extension()
        if extension_path:
            options.add_argument(f'--load-extension={extension_path}')
        
        service = Service()
        self.browser = webdriver.Chrome(service=service, options=options)
        
        # 隐藏webdriver属性
        self.browser.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        self.page = self.browser
        print("✅ Selenium 浏览器已启动")
        return self.browser, self.page
    
    def _allocate_debug_port(self) -> int:
        """分配调试端口"""
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)
            return sock.getsockname()[1]
    
    def _detect_browser_path(self) -> Optional[str]:
        """检测浏览器路径"""
        import platform
        
        if platform.system() == "Windows":
            candidates = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
            ]
            for candidate in candidates:
                if os.path.isfile(candidate):
                    return candidate
        elif platform.system() == "Linux":
            import glob
            candidates = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
            if candidates:
                return candidates[0]
            for candidate in ["/usr/bin/chromium-browser", "/usr/bin/chromium", "/usr/bin/google-chrome"]:
                if os.path.isfile(candidate):
                    return candidate
        
        return None
    
    def stop_browser(self):
        """停止浏览器"""
        if self.browser:
            try:
                if hasattr(self.browser, 'quit'):
                    self.browser.quit()
                else:
                    # DrissionPage
                    self.browser.close()
            except Exception:
                pass
        
        self.browser = None
        self.page = None
        
        # 清理临时目录
        if self.temp_dir and os.path.isdir(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            except Exception:
                pass
        
        self.temp_dir = None
        self.debug_port = None
    
    def wait_for_element(self, selectors: List[str], timeout: int = 10) -> Optional[Any]:
        """等待元素出现"""
        if not self.page:
            return None
        
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if DRSSIONPAGE_AVAILABLE and hasattr(self.page, 'ele'):
                    for selector in selectors:
                        element = self.page.ele(selector, timeout=0.1)
                        if element:
                            return element
                else:
                    # Selenium
                    from selenium.webdriver.common.by import By
                    for selector in selectors:
                        try:
                            if selector.startswith("//"):
                                element = self.page.find_element(By.XPATH, selector)
                            else:
                                element = self.page.find_element(By.CSS_SELECTOR, selector)
                            return element
                        except:
                            continue
            except Exception:
                pass
            time.sleep(0.5)
        return None
    
    def run_js(self, script: str, *args) -> Any:
        """执行JavaScript"""
        if not self.page:
            return None
        
        try:
            if DRSSIONPAGE_AVAILABLE and hasattr(self.page, 'run_js'):
                return self.page.run_js(script, *args)
            else:
                # Selenium
                return self.page.execute_script(script, *args)
        except Exception:
            return None
    
    def check_email_form(self) -> bool:
        """检查邮箱表单是否存在"""
        script = """
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}
return !!Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
"""
        result = self.run_js(script)
        return bool(result)
    
    def check_verify_form(self) -> bool:
        """检查验证码表单是否存在"""
        script = """
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}
const single = Array.from(document.querySelectorAll('input[data-input-otp="true"], input[name="code"], input[autocomplete="one-time-code"]')).find(isVisible);
if (single) return true;
const boxes = Array.from(document.querySelectorAll('input')).filter((n) => isVisible(n) && (n.maxLength === 1 || n.getAttribute('inputmode') === 'numeric'));
return boxes.length >= 4;
"""
        result = self.run_js(script)
        return bool(result)
    
    def fill_email_input(self, email: str) -> bool:
        """填写邮箱输入"""
        script = f"""
const email = arguments[0];
function isVisible(node) {{
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}}
const input = Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
if (!input) return false;
input.focus();
const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
if (nativeSetter) nativeSetter.call(input, email); else input.value = email;
input.dispatchEvent(new Event('input', {{ bubbles: true }}));
input.dispatchEvent(new Event('change', {{ bubbles: true }}));
return true;
"""
        result = self.run_js(script, email)
        return bool(result)
    
    def click_submit_button(self) -> bool:
        """点击提交按钮"""
        script = """
const buttons = Array.from(document.querySelectorAll('button'));
const submitBtn = buttons.find((n) => {
    const text = (n.innerText || n.textContent || '').replace(/\\s+/g, '');
    const t = text.toLowerCase();
    return text === '注册' || text.includes('注册') || t.includes('signup') || t.includes('sign up') || t.includes('next') || t.includes('继续');
});
if (!submitBtn || submitBtn.disabled || submitBtn.getAttribute('aria-disabled') === 'true') return false;
submitBtn.click();
return true;
"""
        result = self.run_js(script)
        return bool(result)


def main():
    """测试框架"""
    framework = OptimizedBrowserFramework()
    
    try:
        print("🎯 测试优化的浏览器框架")
        print("=" * 50)
        
        # 启动浏览器
        browser, page = framework.start_browser()
        
        # 测试访问
        if DRSSIONPAGE_AVAILABLE:
            page.get("https://accounts.x.ai/sign-up")
        else:
            page.get("https://accounts.x.ai/sign-up")
        
        time.sleep(5)
        
        # 检查表单
        has_email = framework.check_email_form()
        has_verify = framework.check_verify_form()
        
        print(f"邮箱表单: {'✅' if has_email else '❌'}")
        print(f"验证码表单: {'✅' if has_verify else '❌'}")
        
        print("✅ 框架测试完成")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    finally:
        framework.stop_browser()


if __name__ == "__main__":
    main()
