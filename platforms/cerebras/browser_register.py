"""Cerebras Cloud 浏览器注册流程（Camoufox）。"""
import random, string, time
from typing import Callable, Optional
from urllib.parse import urlparse

from camoufox.sync_api import Camoufox

CEREBRAS_SIGNUP = "https://cloud.cerebras.ai/signup"
CEREBRAS_LOGIN = "https://cloud.cerebras.ai/login"


def _rand_password() -> str:
    return ''.join(random.choices(string.ascii_uppercase, k=2)) + ''.join(random.choices(string.digits, k=3)) + ''.join(random.choices(string.ascii_lowercase, k=5)) + '!'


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


class CerebrasBrowserRegister:
    def __init__(self, *, headless: bool, proxy: Optional[str] = None, otp_callback: Optional[Callable[[], str]] = None, log_fn: Callable[[str], None] = print):
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.log = log_fn

    def run(self, email: str, password: str = None) -> dict:
        password = password or _rand_password()
        proxy_config = _build_proxy_config(self.proxy)

        launch_opts = {"headless": self.headless}
        if proxy_config:
            launch_opts["proxy"] = proxy_config

        self.log(f"启动 Cerebras 浏览器注册: {email}")

        with Camoufox(**launch_opts) as browser:
            page = browser.new_page()
            from run_headed.turnstile_handler import inject_turnstile_patch
            inject_turnstile_patch(page)
            page.set_viewport_size({"width": 1440, "height": 900})

            # 打开登录页，切换到注册
            self.log("打开 Cerebras 登录页")
            page.goto(CEREBRAS_LOGIN, timeout=30000)
            time.sleep(3)

            # 点击 "Sign up" 链接
            for sel in ['a:has-text("Sign up")', 'a:has-text("Create account")', 'a[href*="signup"]']:
                try:
                    el = page.query_selector(sel)
                    if el and el.is_visible():
                        el.click()
                        self.log(f"已点击注册链接: {sel}")
                        break
                except Exception:
                    continue

            time.sleep(3)
            self.log(f"当前页面: {page.url}")

            # 如果没跳到注册页，直接访问
            if "signup" not in page.url:
                page.goto(CEREBRAS_SIGNUP, timeout=30000)
                time.sleep(3)

            # 填邮箱
            email_sel = 'input[type="email"], input[name="email"], input[placeholder*="email"]'
            page.wait_for_selector(email_sel, timeout=15000)
            page.fill(email_sel, email)
            self.log(f"已填写邮箱: {email}")

            # 点击提交
            for btn_sel in ['button[type="submit"]', 'button:has-text("Continue")', 'button:has-text("Sign up")']:
                try:
                    el = page.query_selector(btn_sel)
                    if el and el.is_visible():
                        el.click()
                        self.log(f"已点击: {btn_sel}")
                        break
                except Exception:
                    continue

            time.sleep(5)

            # 等待OTP输入
            otp_input = None
            for _ in range(20):
                otp_input = page.query_selector('input[placeholder*="code"], input[placeholder*="Code"], input[name="code"]')
                if otp_input:
                    break
                time.sleep(1)

            if not otp_input:
                # 截图诊断
                try:
                    page.screenshot(path="run_headed/screenshots/cerebras_stuck.png")
                except Exception:
                    pass
                body_text = page.inner_text("body")[:500] if page.query_selector("body") else ""
                self.log(f"页面内容: {body_text}")
                raise RuntimeError(f"未找到OTP输入框, url={page.url}")

            # 获取验证码
            if not self.otp_callback:
                raise RuntimeError("需要 otp_callback")
            code = self.otp_callback()
            if not code:
                raise RuntimeError("未获取到验证码")

            otp_input.fill(str(code).strip())
            self.log(f"已填写验证码: {code}")

            # 提交OTP
            for btn_sel in ['button[type="submit"]', 'button:has-text("Verify")', 'button:has-text("Continue")']:
                try:
                    el = page.query_selector(btn_sel)
                    if el and el.is_visible():
                        el.click()
                        break
                except Exception:
                    continue

            time.sleep(5)

            # 填写密码
            pwd_sel = 'input[type="password"], input[name="password"]'
            try:
                page.wait_for_selector(pwd_sel, timeout=15000)
                page.fill(pwd_sel, password)
                self.log(f"已填写密码")
            except Exception as e:
                self.log(f"密码填写失败(可能跳过): {e}")

            # 最终提交
            for btn_sel in ['button[type="submit"]', 'button:has-text("Create")', 'button:has-text("Continue")']:
                try:
                    el = page.query_selector(btn_sel)
                    if el and el.is_visible():
                        el.click()
                        break
                except Exception:
                    continue

            time.sleep(5)
            self.log(f"注册完成: {page.url}")

            # 尝试获取API key
            try:
                page.goto("https://cloud.cerebras.ai/api-keys", timeout=15000)
                time.sleep(2)
                key_text = page.inner_text("body")
                self.log(f"API Keys页面: {key_text[:200]}")
            except Exception:
                pass

            return {"email": email, "password": password, "api_key": ""}
