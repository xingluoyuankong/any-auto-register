"""
Grok 浏览器注册 - 使用 grok-register-main 的成功配置
完全复制 grok-register-main 的 DrissionPage 配置，解决黑屏问题
"""
import time
import tempfile
import socket
import random
from typing import Callable, Optional
from urllib.parse import urlparse
from pathlib import Path

try:
    from DrissionPage import Chromium, ChromiumOptions
    DRISSIONPAGE_AVAILABLE = True
except ImportError:
    DRISSIONPAGE_AVAILABLE = False
    print("警告: DrissionPage 未安装，尝试使用 Camoufox")
    try:
        from camoufox.sync_api import Camoufox
        CAMOUFOX_AVAILABLE = True
    except ImportError:
        CAMOUFOX_AVAILABLE = False
        print("错误: DrissionPage 和 Camoufox 都未安装")

class DomainRejectedError(RuntimeError):
    """邮箱域名被拒绝异常"""
    pass

ACCOUNTS_URL = "https://accounts.x.ai"
EXTENSION_PATH = "E:/API管理工具/grok-register-main/turnstilePatch"

def _build_proxy_config(proxy: Optional[str]) -> Optional[dict]:
    if not proxy:
        return None
    parsed = urlparse(proxy)
    if not parsed.scheme or not parsed.hostname or not parsed.port:
        return {"server": proxy}
    config = {"server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"}
    if parsed.username:
        config["username"] = parsed.username
    if parsed.password:
        config["password"] = parsed.password
    return config

def _get_cookies(page, names: list) -> dict:
    """获取 cookies"""
    if hasattr(page, 'context'):
        # Camoufox
        return {c["name"]: c["value"] for c in page.context.cookies() if c["name"] in names}
    else:
        # DrissionPage
        cookies = page.cookies()
        return {c['name']: c['value'] for c in cookies if c['name'] in names}

def _wait_for_cookies(page, names: list, timeout: int = 120) -> dict:
    """等待 cookies"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = _get_cookies(page, names)
        if all(n in found for n in names):
            return found
        time.sleep(1)
    return _get_cookies(page, names)

def allocate_debug_port() -> int:
    """分配调试端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return sock.getsockname()[1]

def create_browser_options_grok_main(proxy: Optional[str] = None) -> ChromiumOptions:
    """创建 grok-register-main 风格的浏览器选项"""
    browser_options = ChromiumOptions()
    browser_options.set_argument("--no-sandbox")
    browser_options.set_argument("--disable-gpu")
    browser_options.set_argument("--disable-dev-shm-usage")
    browser_options.set_argument("--disable-software-rasterizer")
    browser_options.set_argument("--disable-background-networking")
    browser_options.set_argument("--disable-default-apps")
    browser_options.set_argument("--disable-renderer-backgrounding")
    browser_options.set_argument("--disable-popup-blocking")
    browser_options.set_timeouts(base=1)
    
    # 添加 Turnstile 扩展
    if Path(EXTENSION_PATH).exists():
        browser_options.add_extension(EXTENSION_PATH)
        print(f"✅ 已添加 Turnstile 扩展: {EXTENSION_PATH}")
    else:
        print(f"⚠️ Turnstile 扩展路径不存在: {EXTENSION_PATH}")
    
    # 设置代理
    if proxy:
        browser_options.set_proxy(proxy)
    
    return browser_options

class GrokBrowserRegisterGrokMain:
    """使用 grok-register-main 配置的 Grok 浏览器注册器"""
    
    def __init__(
        self,
        *,
        headless: bool,
        proxy: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        log_fn: Callable[[str], None] = print,
    ):
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.log = log_fn
        self.browser = None
        self.page = None
        self._chrome_temp_dir = ""

    def start_browser(self):
        """启动浏览器 - 使用 grok-register-main 的方式"""
        self.log("启动浏览器 (grok-register-main 配置)")
        
        if DRISSIONPAGE_AVAILABLE:
            # 使用 DrissionPage (grok-register-main 的方式)
            temp_root = Path(tempfile.gettempdir()) / "grok_register_cache"
            temp_root.mkdir(parents=True, exist_ok=True)
            self._chrome_temp_dir = tempfile.mkdtemp(prefix="chrome_", dir=str(temp_root))
            
            browser_options = create_browser_options_grok_main(self.proxy)
            browser_options.set_user_data_path(self._chrome_temp_dir)
            
            debug_port = allocate_debug_port()
            browser_options.set_local_port(debug_port)
            
            self.browser = Chromium(browser_options)
            tabs = self.browser.get_tabs()
            self.page = tabs[-1] if tabs else self.browser.new_tab()
            
            self.log(f"✅ DrissionPage 浏览器启动成功 (端口: {debug_port})")
            
        elif CAMOUFOX_AVAILABLE:
            # 回退到 Camoufox
            self.log("回退使用 Camoufox")
            proxy_config = _build_proxy_config(self.proxy)
            launch_opts = {"headless": self.headless}
            if proxy_config:
                launch_opts["proxy"] = proxy_config
            
            self.browser = Camoufox(**launch_opts)
            self.page = self.browser.new_page()
            self.log("✅ Camoufox 浏览器启动成功")
            
        else:
            raise RuntimeError("没有可用的浏览器库")

    def stop_browser(self):
        """停止浏览器"""
        if self.browser is not None:
            try:
                if hasattr(self.browser, 'quit'):
                    self.browser.quit()
                elif hasattr(self.browser, 'close'):
                    self.browser.close()
            except Exception:
                pass
        
        self.browser = None
        self.page = None
        
        # 清理临时目录
        if self._chrome_temp_dir and Path(self._chrome_temp_dir).exists():
            import shutil
            try:
                shutil.rmtree(self._chrome_temp_dir, ignore_errors=False)
            except Exception:
                time.sleep(0.1)
                shutil.rmtree(self._chrome_temp_dir, ignore_errors=True)
        self._chrome_temp_dir = ""

    def run(self, email: str, password: str) -> dict:
        """运行注册流程"""
        try:
            self.start_browser()
            
            # 打开注册页
            self.log("打开 Grok 注册页")
            self.page.get(f"{ACCOUNTS_URL}/sign-up?redirect=grok-com", timeout=30)
            time.sleep(3)

            # 点击邮箱注册按钮
            try:
                if hasattr(self.page, 'run_js'):
                    # DrissionPage
                    clicked = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        const candidates = Array.from(document.querySelectorAll('button, a, [role="button"]'));
                        const target = candidates.find((node) => {
                            if (!isVisible(node) || node.disabled || node.getAttribute('aria-disabled') === 'true') return false;
                            const text = (node.innerText || node.textContent || '').replace(/\\s+/g, '').toLowerCase();
                            return text.includes('使用邮箱注册') || text.includes('signupwithemail') || text.includes('signupemail') || text.includes('continuewithemail') || text.includes('email');
                        });
                        if (!target) return false;
                        target.click();
                        return true;
                    """)
                    if clicked:
                        time.sleep(2)
                else:
                    # Camoufox
                    btn_email_sel = 'button:has-text("Sign up with email")'
                    if self.page.query_selector(btn_email_sel):
                        self.page.click(btn_email_sel)
                        time.sleep(2)
            except Exception as e:
                self.log(f"点击邮箱按钮异常: {e}")

            # 填写邮箱
            email_sel = 'input[type="email"], input[name="email"], input[name="username"]'
            try:
                if hasattr(self.page, 'ele'):
                    # DrissionPage
                    email_input = self.page.ele(email_sel, timeout=15)
                    if email_input:
                        email_input.input(email)
                        self.log(f"✅ 邮箱已填写: {email}")
                else:
                    # Camoufox
                    self.page.wait_for_selector(email_sel, timeout=15000)
                    self.page.fill(email_sel, email)
                    self.log(f"✅ 邮箱已填写: {email}")
            except Exception as e:
                self.log(f"邮箱填写失败: {e}")

            # 提交邮箱
            btn_sel = 'button[type="submit"], button[data-testid="continue"]'
            try:
                if hasattr(self.page, 'ele'):
                    submit_btn = self.page.ele(btn_sel, timeout=5)
                    if submit_btn:
                        submit_btn.click()
                else:
                    if self.page.query_selector(btn_sel):
                        self.page.click(btn_sel)
                time.sleep(3)
            except Exception as e:
                self.log(f"提交邮箱失败: {e}")

            # 等待验证码页面
            self.log("等待验证码页面...")
            try:
                if hasattr(self.page, 'ele'):
                    code_input = self.page.ele('input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]', timeout=20)
                else:
                    self.page.wait_for_selector('input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]', timeout=20000)
            except Exception as e:
                self.log(f"未进入验证码页面: {e}")
                raise

            # 获取验证码
            if not self.otp_callback:
                raise RuntimeError("需要提供 otp_callback")
            
            self.log("等待验证码...")
            code = self.otp_callback()
            if not code:
                raise RuntimeError("未获取到验证码")

            # 填写验证码
            clean_code = code.replace("-", "")
            try:
                if hasattr(self.page, 'ele'):
                    code_input = self.page.ele('input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]')
                    if code_input:
                        code_input.input(clean_code)
                else:
                    code_sel = 'input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]'
                    self.page.fill(code_sel, clean_code, force=True)
                self.log(f"✅ 验证码已填写: {clean_code}")
            except Exception as e:
                self.log(f"验证码填写失败: {e}")

            # 提交验证码
            confirm_btn = 'button:has-text("Confirm email")'
            try:
                if hasattr(self.page, 'ele'):
                    if self.page.ele(confirm_btn, timeout=5):
                        self.page.ele(confirm_btn).click()
                    elif self.page.ele(btn_sel, timeout=5):
                        self.page.ele(btn_sel).click()
                else:
                    if self.page.query_selector(confirm_btn):
                        self.page.click(confirm_btn)
                    elif self.page.query_selector(btn_sel):
                        self.page.click(btn_sel)
                time.sleep(3)
            except Exception as e:
                self.log(f"提交验证码失败: {e}")

            # 等待密码页面
            self.log("等待密码填写页面...")
            for _ in range(15):
                try:
                    if hasattr(self.page, 'ele'):
                        if self.page.ele('input[name="password"], input[type="password"]', timeout=2):
                            break
                    else:
                        if self.page.query_selector('input[name="password"], input[type="password"]'):
                            break
                except:
                    pass
                time.sleep(1)

            # 填写密码
            pass_sel = 'input[name="password"], input[type="password"]'
            try:
                if hasattr(self.page, 'ele'):
                    password_input = self.page.ele(pass_sel, timeout=10)
                    if password_input:
                        password_input.input(password)
                        self.log(f"✅ 密码已填写: {password[:8]}...")
                else:
                    if self.page.query_selector(pass_sel):
                        self.page.click(pass_sel)
                        self.page.keyboard.press("Control+a")
                        self.page.fill(pass_sel, password, force=True)
                        self.log(f"✅ 密码已填写: {password[:8]}...")
            except Exception as e:
                self.log(f"密码填写失败: {e}")

            # 提交注册
            submit_btn = 'button:has-text("Complete sign up"), button:has-text("Sign up"), button[type="submit"]'
            try:
                if hasattr(self.page, 'ele'):
                    if self.page.ele(submit_btn, timeout=5):
                        self.page.ele(submit_btn).click()
                    elif self.page.ele(btn_sel, timeout=5):
                        self.page.ele(btn_sel).click()
                else:
                    if self.page.query_selector(submit_btn):
                        self.page.click(submit_btn)
                    elif self.page.query_selector(btn_sel):
                        self.page.click(btn_sel)
                time.sleep(3)
            except Exception as e:
                self.log(f"提交注册失败: {e}")

            # 等待 SSO Cookie
            self.log("等待 SSO Cookie...")
            cookies = _wait_for_cookies(self.page, ["sso"], timeout=90)
            sso = cookies.get("sso", "")
            
            if not sso:
                raise RuntimeError("未获取到 SSO Cookie")
            
            sso_rw = _get_cookies(self.page, ["sso-rw"]).get("sso-rw", "")
            self.log(f"🎉 注册成功: {email}")
            
            return {
                "email": email, 
                "password": password, 
                "sso": sso, 
                "sso_rw": sso_rw
            }

        except Exception as e:
            self.log(f"❌ 注册失败: {e}")
            raise
        finally:
            self.stop_browser()

# 便捷函数
def create_grok_register_grok_main(
    headless: bool = False,
    proxy: Optional[str] = None,
    otp_callback: Optional[Callable[[], str]] = None,
    log_fn: Callable[[str], None] = print
) -> GrokBrowserRegisterGrokMain:
    """创建 grok-register-main 风格的注册器"""
    return GrokBrowserRegisterGrokMain(
        headless=headless,
        proxy=proxy,
        otp_callback=otp_callback,
        log_fn=log_fn
    )
