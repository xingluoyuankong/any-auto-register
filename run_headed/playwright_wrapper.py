"""
Playwright Camoufox 兼容包装器
当 Camoufox 浏览器二进制不可用时，使用 Playwright Chromium 代替
提供与 camoufox.sync_api.Camoufox 兼容的 API
"""
import os
import sys
import time
from typing import Optional
from urllib.parse import urlparse


def _check_camoufox_binary() -> bool:
    """检查 Camoufox 浏览器二进制是否存在"""
    try:
        import camoufox
        local_appdata = os.environ.get('LOCALAPPDATA', '')
        cache_dir = os.path.join(local_appdata, 'camoufox', 'camoufox')
        if not os.path.isdir(cache_dir):
            return False
        for root, dirs, files in os.walk(cache_dir):
            for f in files:
                if f.endswith('.exe'):
                    return True
            break
        return False
    except Exception:
        return False


# 检查 Camoufox 是否可用（模块+二进制都可用）
CAMOUFOX_AVAILABLE = False
_Camoufox = None
if _check_camoufox_binary():
    try:
        from camoufox.sync_api import Camoufox as _Camoufox
        CAMOUFOX_AVAILABLE = True
    except Exception:
        pass


class PlaywrightCamoufoxWrapper:
    """Playwright 包装器，提供 Camoufox 兼容 API"""
    
    def __init__(self, **kwargs):
        self._headless = kwargs.pop('headless', False)
        self._proxy_config = kwargs.pop('proxy', None)
        self._extra_args = kwargs
        self._playwright = None
        self._browser = None
        self._context = None
        self._pages = []
    
    def _build_proxy_config(self):
        """构建 Playwright 代理配置"""
        if not self._proxy_config:
            return None
        if isinstance(self._proxy_config, dict):
            server = self._proxy_config.get('server', '')
            username = self._proxy_config.get('username', '')
            password = self._proxy_config.get('password', '')
        else:
            parsed = urlparse(str(self._proxy_config))
            server = f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"
            username = parsed.username or ''
            password = parsed.password or ''
        if not server:
            return None
        config = {"server": server}
        if username:
            config["username"] = username
            config["password"] = password
        return config
    
    def __enter__(self):
        from playwright.sync_api import sync_playwright
        
        self._playwright = sync_playwright().start()
        
        # 使用真实系统Chrome (CDP模式，绕过Cloudflare检测)
        chrome_paths = [
            r"C:\Users\XZXyuan\AppData\Local\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
        chrome_exe = None
        for p in chrome_paths:
            if os.path.exists(p):
                chrome_exe = p
                break
        
        launch_args = [
            '--disable-blink-features=AutomationControlled',
            '--disable-features=IsolateOrigins,site-per-process',
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-infobars',
            '--disable-dev-shm-usage',
            '--window-size=1440,900',
        ]
        
        browser_launch_opts = {
            'headless': self._headless,
            'args': launch_args,
        }
        
        if chrome_exe:
            browser_launch_opts['executable_path'] = chrome_exe
            print(f"[Browser] 使用真实 Chrome: {chrome_exe}")
        else:
            browser_launch_opts['channel'] = 'chrome'  # Playwright 自动找系统Chrome
            print("[Browser] 使用系统 Chrome")
        
        proxy = self._build_proxy_config()
        if proxy:
            browser_launch_opts['proxy'] = proxy
        
        self._browser = self._playwright.chromium.launch(**browser_launch_opts)
        
        # 创建上下文（带反检测）
        context_opts = {
            'viewport': {'width': 1440, 'height': 900},
            'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36',
            'locale': 'en-US',
            'timezone_id': 'America/New_York',
        }
        
        if proxy:
            context_opts['proxy'] = proxy
        
        self._context = self._browser.new_context(**context_opts)
        
        # 注入反检测脚本
        self._context.add_init_script("""
(function() {
    // 隐藏自动化标记
    delete navigator.__proto__.webdriver;
    Object.defineProperty(navigator, 'webdriver', { get: () => false });
    
    // 伪造 plugins
    Object.defineProperty(navigator, 'plugins', {
        get: () => [1, 2, 3, 4, 5]
    });
    
    // 伪造 languages
    Object.defineProperty(navigator, 'languages', {
        get: () => ['en-US', 'en']
    });
    
    // Chrome runtime
    window.chrome = { runtime: {} };
    
    // 权限伪装
    const originalQuery = window.navigator.permissions.query;
    window.navigator.permissions.query = (parameters) => (
        parameters.name === 'notifications' ?
        Promise.resolve({ state: Notification.permission }) :
        originalQuery(parameters)
    );
    
    // screenX/Y for mouse events
    var screenX = Math.floor(Math.random() * (1200 - 800 + 1)) + 800;
    var screenY = Math.floor(Math.random() * (600 - 400 + 1)) + 400;
    Object.defineProperty(MouseEvent.prototype, 'screenX', {
        get: function() { return (this.clientX || 0) + screenX; },
        configurable: true
    });
    Object.defineProperty(MouseEvent.prototype, 'screenY', {
        get: function() { return (this.clientY || 0) + screenY; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenX', {
        get: function() { return (this.clientX || 0) + screenX; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenY', {
        get: function() { return (this.clientY || 0) + screenY; },
        configurable: true
    });
})();
""")
        
        return self
    
    def __exit__(self, *args):
        # 在关闭浏览器前保存最后的页面状态
        exc_type = args[0] if args else None
        if exc_type is not None and self._pages:
            try:
                last_page = self._pages[-1]
                last_page.screenshot(path="run_headed/screenshots/error_on_close.png")
            except Exception:
                pass
        try:
            if self._context:
                self._context.close()
        except Exception:
            pass
        try:
            if self._browser:
                self._browser.close()
        except Exception:
            pass
        try:
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
    
    def new_page(self):
        """创建新页面 - 兼容 Camoufox API"""
        if not self._context:
            raise RuntimeError("浏览器未初始化，请使用 'with' 语句")
        page = self._context.new_page()
        self._pages.append(page)
        # 全局页面跟踪 - 用于错误时截图
        set_tracked_page(page)
        return page
    
    @property
    def pages(self):
        return self._pages


# 模块级 Camoufox 别名 - 自动回退
if CAMOUFOX_AVAILABLE:
    Camoufox = _Camoufox
    BROWSER_BACKEND = "Camoufox (原生)"
else:
    Camoufox = PlaywrightCamoufoxWrapper
    BROWSER_BACKEND = "Playwright (Camoufox 回退)"


def get_browser_backend() -> str:
    """返回当前使用的浏览器后端"""
    return BROWSER_BACKEND


# 全局页面引用 - 用于错误时截图
_last_known_page = None

def set_tracked_page(page):
    global _last_known_page
    _last_known_page = page

def get_last_page():
    return _last_known_page
