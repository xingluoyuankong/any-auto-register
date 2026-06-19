"""
Grok 浏览器注册 - Camoufox版 + 完整Cloudflare Turnstile处理
借鉴OpenBlockLabs的CF全页拦截处理
"""
import random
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

# ── CF 全页拦截检测 ──
def _is_cf_full_block(page) -> bool:
    try:
        content = page.content().lower()
        signals = ["just a moment", "checking your browser", "verifying you are human",
                   "verify you are human", "performing security verification",
                   "security check to access", "ray id"]
        if any(token in content for token in signals):
            has_form = bool(page.query_selector('input[name="email"], input[type="email"]'))
            if not has_form:
                return True
    except Exception:
        pass
    return False

# ── Turnstile 处理 ──
def _has_turnstile_iframe(page) -> bool:
    try:
        for frame in page.frames:
            if "challenges.cloudflare.com" in frame.url:
                return True
        return bool(page.evaluate("""() => Array.from(document.querySelectorAll('iframe'))
            .some(f => (f.src||'').includes('challenges.cloudflare.com'))"""))
    except Exception:
        return False

def _is_turnstile_modal_visible(page) -> bool:
    try:
        content = page.content().lower()
        signals = ["confirm you are human", "verify you are human", "verifying you are human",
                   "performing security verification"]
        if any(token in content for token in signals):
            return True
        return _has_turnstile_iframe(page)
    except Exception:
        return False

def _click_turnstile_in_iframe(page, log_fn=print) -> bool:
    from run_headed.turnstile_handler import click_turnstile_in_iframe
    return click_turnstile_in_iframe(page, log_fn)

def _wait_cf_full_block_clear(page, timeout=120, log_fn=print):
    deadline = time.time() + timeout
    warned = False
    clicked = False
    while time.time() < deadline:
        if not _is_cf_full_block(page):
            return
        if not warned:
            log_fn("[CF] 检测到全页拦截，尝试点击Turnstile...")
            warned = True
        try:
            viewport = page.viewport_size or {"width": 1280, "height": 720}
            for _ in range(3):
                page.mouse.move(random.randint(100, viewport["width"] - 100),
                                random.randint(100, viewport["height"] - 100))
                time.sleep(random.uniform(0.1, 0.3))
        except Exception:
            pass
        if not clicked:
            clicked = _click_turnstile_in_iframe(page, log_fn)
            time.sleep(1)
        else:
            time.sleep(2)
    raise RuntimeError(f"Cloudflare 全页验证未通过: {page.url}")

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
        
        launch_opts = {
            "headless": self.headless,
            "args": [
                "--window-size=1200,700",
                "--disable-blink-features=AutomationControlled",
            ]
        }
        if proxy:
            launch_opts["proxy"] = proxy

        self.log(f"启动浏览器 (窗口: 1200x700)")
        
        try:
            with Camoufox(**launch_opts) as browser:
                page = browser.new_page()
                from run_headed.turnstile_handler import inject_turnstile_patch
                inject_turnstile_patch(page)
                page.set_viewport_size({"width": 1200, "height": 700})
                self.log("✅ 浏览器启动成功")

                # === 打开注册页 + CF 全页拦截处理 ===
                self.log("打开 Grok 注册页")
                page.goto(f"{ACCOUNTS_URL}/sign-up", timeout=30000)
                time.sleep(3)
                _wait_cf_full_block_clear(page, timeout=30, log_fn=self.log)
                self.log(f"当前页面: {page.url}")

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

                # 提交邮箱 (先按Enter在email字段，再尝试按钮)
                self.log("提交邮箱...")
                submitted = False
                # 方式1: 在email字段按Enter提交
                try:
                    page.click(email_sel)
                    time.sleep(0.3)
                    page.keyboard.press("Enter")
                    self.log("已按Enter提交邮箱")
                    time.sleep(2)
                    if "sign-up" not in page.url or page.query_selector('input[name="code"]'):
                        submitted = True
                except Exception:
                    pass
                # 方式2: 点击按钮
                if not submitted:
                    for btn_sel in [
                        'button:has-text("Sign up")',
                        'button[type="submit"]',
                        'button',
                    ]:
                        try:
                            el = page.query_selector(btn_sel)
                            if el and el.is_visible():
                                el.evaluate("el => el.click()")
                                self.log(f"JS点击: {btn_sel}")
                                submitted = True
                                break
                        except Exception:
                            continue
                if not submitted:
                    try:
                        page.evaluate("""
                            document.querySelector('form')?.requestSubmit()
                        """)
                        self.log("已通过form.requestSubmit()提交")
                    except Exception:
                        pass
                time.sleep(3)

                # CF拦截 + Turnstile处理
                _wait_cf_full_block_clear(page, timeout=60, log_fn=self.log)
                try:
                    from run_headed.turnstile_handler import wait_and_click_turnstile
                    wait_and_click_turnstile(page, timeout=15, log_fn=self.log)
                except Exception:
                    pass

                # 等待验证码页面 (带页面诊断)
                try:
                    page.wait_for_selector('input[name="code"], input[placeholder*="code"], input[placeholder*="Code"]', timeout=20000)
                except Exception as e:
                    page_text = page.inner_text("body") if page.query_selector("body") else ""
                    page_url = page.url
                    self.log(f"[诊断] 页面URL: {page_url}")
                    self.log(f"[诊断] 页面文本前500字: {page_text[:500]}")
                    if "rejected" in page_text.lower():
                        domain = email.split("@")[-1]
                        raise DomainRejectedError(f"邮箱域名被拒绝: {domain}")
                    raise RuntimeError(f"未进入验证码页面: url={page_url}, text={page_text[:200]}")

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

                # 处理可能的Turnstile后再等profile页
                _wait_cf_full_block_clear(page, timeout=30, log_fn=self.log)

                # 等待姓名/密码页面
                self.log("等待姓名/密码填写步骤")
                for _ in range(15):
                    if page.query_selector('input[name="given_name"], input[placeholder*="First"], input[name="password"], input[type="password"]'):
                        break
                    time.sleep(1)

                # 填写姓名
                sel_fname = 'input[name="given_name"], input[name="givenName"], input[placeholder*="First"]'
                sel_lname = 'input[name="family_name"], input[name="familyName"], input[placeholder*="Last"]'
                if page.query_selector(sel_fname):
                    import string as _str
                    first = ''.join(random.choices(_str.ascii_lowercase, k=5)).capitalize()
                    last = ''.join(random.choices(_str.ascii_lowercase, k=5)).capitalize()
                    page.fill(sel_fname, first)
                    if page.query_selector(sel_lname):
                        page.fill(sel_lname, last)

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
                    except Exception as e:
                        self.log(f"密码填写异常: {e}")

                # 勾选复选框
                for cb in page.query_selector_all('input[type="checkbox"]'):
                    try:
                        cb.click(force=True)
                    except Exception:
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
                self.log(f"Grok 注册成功: {email}")
                return {"email": email, "password": password, "sso": sso, "sso_rw": sso_rw}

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
