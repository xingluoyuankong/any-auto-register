"""
Grok 浏览器注册 - 修复黑屏和窗口大小问题
简化配置，确保稳定运行
"""
import time
from typing import Callable, Optional
from urllib.parse import urlparse

try:
    from camoufox.sync_api import Camoufox
    CAMOUFOX_AVAILABLE = True
except ImportError:
    CAMOUFOX_AVAILABLE = False
    print("警告: Camoufox 未安装")

class DomainRejectedError(RuntimeError):
    """邮箱域名被拒绝异常"""
    pass

ACCOUNTS_URL = "https://accounts.x.ai"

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
    return {c["name"]: c["value"] for c in page.context.cookies() if c["name"] in names}

def _wait_for_cookies(page, names: list, timeout: int = 120) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = _get_cookies(page, names)
        if all(n in found for n in names):
            return found
        time.sleep(1)
    return _get_cookies(page, names)

class GrokBrowserRegisterFixed:
    """修复版 Grok 浏览器注册器"""
    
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

    def run(self, email: str, password: str) -> dict:
        proxy = _build_proxy_config(self.proxy)
        
        # 简化浏览器配置 - 修复黑屏和窗口大小
        launch_opts = {
            "headless": self.headless,
            # 最小化参数，避免冲突
            "args": [
                "--window-size=1200,700",  # 稍微小一点的窗口
                "--disable-blink-features=AutomationControlled",  # 反检测
            ]
        }
        
        if proxy:
            launch_opts["proxy"] = proxy

        self.log(f"启动浏览器 (窗口: 1200x700)")
        
        try:
            with Camoufox(**launch_opts) as browser:
                page = browser.new_page()
                
                # 设置视口大小
                page.set_viewport_size({"width": 1200, "height": 700})
                self.log("✅ 浏览器启动成功，窗口大小: 1200x700")
                
                # 打开注册页
                self.log("打开 Grok 注册页")
                page.goto(f"{ACCOUNTS_URL}/sign-up", timeout=30000)
                time.sleep(3)  # 增加等待时间确保页面加载

                # 点击邮箱注册按钮
                btn_email_sel = 'button:has-text("Sign up with email")'
                if page.query_selector(btn_email_sel):
                    page.click(btn_email_sel)
                    time.sleep(2)

                # 填写邮箱
                email_sel = 'input[type="email"], input[name="email"], input[name="username"]'
                page.wait_for_selector(email_sel, timeout=15000)
                page.fill(email_sel, email)
                self.log(f"✅ 邮箱已填写: {email}")

                # 提交邮箱
                btn_sel = 'button[type="submit"], button[data-testid="continue"]'
                if page.query_selector(btn_sel):
                    page.click(btn_sel)
                time.sleep(3)

                # 等待验证码页面
                try:
                    page.wait_for_selector('input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]', timeout=20000)
                except Exception as e:
                    # 检查错误信息
                    page_text = page.inner_text("body") if page.query_selector("body") else ""
                    if "rejected" in page_text.lower():
                        domain = email.split("@")[-1]
                        raise DomainRejectedError(f"邮箱域名被拒绝: {domain}")
                    raise RuntimeError(f"未进入验证码页面: {e}")

                # 获取验证码
                if not self.otp_callback:
                    raise RuntimeError("需要提供 otp_callback")
                
                self.log("等待验证码...")
                code = self.otp_callback()
                if not code:
                    raise RuntimeError("未获取到验证码")

                # 填写验证码
                code_sel = 'input[name="code"], input[data-input-otp="true"]'
                if not page.query_selector(code_sel):
                    code_sel = 'input[placeholder*="code"], input[placeholder*="Code"]'
                
                clean_code = code.replace("-", "")
                page.fill(code_sel, clean_code, force=True)
                self.log(f"✅ 验证码已填写: {clean_code}")

                # 提交验证码
                confirm_btn = 'button:has-text("Confirm email")'
                if page.query_selector(confirm_btn):
                    page.click(confirm_btn, force=True)
                elif page.query_selector(btn_sel):
                    page.click(btn_sel, force=True)
                time.sleep(3)

                # 等待姓名/密码页面
                self.log("等待姓名/密码填写步骤")
                for _ in range(15):
                    if page.query_selector('input[name="given_name"], input[placeholder*="First"], input[name="password"], input[type="password"]'):
                        break
                    time.sleep(1)

                # 填写姓名
                if page.query_selector('input[name="given_name"], input[name="givenName"], input[placeholder*="First"]'):
                    import random, string
                    first = ''.join(random.choices(string.ascii_lowercase, k=5)).capitalize()
                    last = ''.join(random.choices(string.ascii_lowercase, k=5)).capitalize()
                    
                    fname_sel = 'input[name="given_name"], input[name="givenName"], input[placeholder*="First"]'
                    if page.query_selector(fname_sel):
                        page.fill(fname_sel, first)
                    
                    lname_sel = 'input[name="family_name"], input[name="familyName"], input[placeholder*="Last"]'
                    if page.query_selector(lname_sel):
                        page.fill(lname_sel, last)

                # 等待密码框
                for _ in range(10):
                    if page.query_selector('input[name="password"], input[type="password"]'):
                        break
                    time.sleep(1)

                # 填写密码
                pass_sel = 'input[name="password"], input[type="password"]'
                if page.query_selector(pass_sel):
                    self.log("填写密码")
                    try:
                        page.click(pass_sel)
                        page.keyboard.press("Control+a")
                        page.fill(pass_sel, password, force=True)
                        self.log(f"✅ 密码已填写: {password[:8]}...")
                    except Exception as e:
                        self.log(f"密码填写异常: {e}")

                # 点击复选框
                checkboxes = page.query_selector_all('input[type="checkbox"]')
                for cb in checkboxes:
                    try:
                        cb.click(force=True)
                    except:
                        pass

                # 提交注册
                submit_btn = 'button:has-text("Complete sign up"), button:has-text("Sign up"), button[type="submit"]'
                if page.query_selector(submit_btn):
                    page.click(submit_btn)
                elif page.query_selector(btn_sel):
                    page.click(btn_sel)
                time.sleep(3)

                # 等待 SSO Cookie
                self.log("等待 SSO Cookie...")
                cookies = _wait_for_cookies(page, ["sso"], timeout=90)
                sso = cookies.get("sso", "")
                
                if not sso:
                    raise RuntimeError("未获取到 SSO Cookie")
                
                sso_rw = _get_cookies(page, ["sso-rw"]).get("sso-rw", "")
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

# 便捷函数
def create_grok_register_fixed(
    headless: bool = False,
    proxy: Optional[str] = None,
    otp_callback: Optional[Callable[[], str]] = None,
    log_fn: Callable[[str], None] = print
) -> GrokBrowserRegisterFixed:
    """创建修复版 Grok 注册器"""
    return GrokBrowserRegisterFixed(
        headless=headless,
        proxy=proxy,
        otp_callback=otp_callback,
        log_fn=log_fn
    )
