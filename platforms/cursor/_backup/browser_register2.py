"""Cursor 可视浏览器注册流程2（Trae式 localhost callback 版本）。

设计目标：
  1. 与现有 Cursor 浏览器注册流程并列存在，不破坏旧流程
  2. Flow2 优先走类似 Trae 的本地 callback server + localhost redirect 链路
  3. 注册成功后优先使用 localhost 回调里的 code/state，再落到 cursor.com 完成 token 兑换
  4. 若 localhost callback 未触发，再 fallback 到 cookie 观察，避免流程完全卡死

主要阶段：
  - sign_up_form      注册页（名字/邮箱）
  - turnstile         Cloudflare Turnstile 挑战
  - password_form     设置密码页
  - phone_form        手机验证页（可选）
  - otp_form          邮箱验证码页
  - callback          已到达 localhost callback
  - done              已拿到 WorkosCursorSessionToken
"""

import json
import random
import string
import time
import uuid
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Callable, Optional
from urllib.parse import quote, urlparse, parse_qs

from camoufox.sync_api import Camoufox

from platforms.cursor.browser_register import (
    AUTH,
    CURSOR,
    TURNSTILE_SITEKEY,
    _build_proxy_config,
    _click_continue,
    _click_turnstile_in_iframe,
    _get_token_from_cookies,
    _get_turnstile_sitekey,
    _handle_turnstile,
    _inject_turnstile,
    _is_cf_full_block,
    _is_turnstile_modal_visible,
    _wait_cf_full_block_clear,
    _wait_for_token,
)

CURSOR_AUTH_CLIENT_ID = "client_01GS6W3C96KW4WRS6Z93JCE2RJ"
CURSOR_LOCAL_CALLBACK_PATH = "/authorize"
FLOW2_PAGE_TIMEOUT = 30
FLOW2_DEADLINE_SECONDS = 240
FLOW2_CALLBACK_TIMEOUT = 90


class _CursorAuthCallbackHandler(BaseHTTPRequestHandler):
    callback_data = None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == CURSOR_LOCAL_CALLBACK_PATH:
            _CursorAuthCallbackHandler.callback_data = {
                "path": parsed.path,
                "query": dict(parse_qs(parsed.query)),
                "url": self.path,
            }
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                b"<html><body><h2>Cursor callback received.</h2><p>You can close this tab now.</p></body></html>"
            )
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


def _start_cursor_auth_callback_server(port: int = 0):
    _CursorAuthCallbackHandler.callback_data = None
    server = HTTPServer(("127.0.0.1", port), _CursorAuthCallbackHandler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port


def _stop_cursor_auth_callback_server(server) -> None:
    try:
        server.shutdown()
    except Exception:
        pass


def _is_local_callback_url(url: str) -> bool:
    try:
        parsed = urlparse(url or "")
        return (parsed.hostname or "").lower() in {"127.0.0.1", "localhost"}
    except Exception:
        return False


class CursorBrowserRegisterFlow2:
    """Cursor 可视浏览器注册流程2（localhost callback 版）。"""

    def __init__(
        self,
        *,
        captcha=None,
        headless: bool = True,
        proxy: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        phone_callback: Optional[Callable[[], str]] = None,
        log_fn: Callable[[str], None] = print,
    ):
        self.captcha = captcha
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.phone_callback = phone_callback
        self.log = log_fn

    def _solve_turnstile(self, url: str, sitekey: str) -> Optional[str]:
        if not self.captcha:
            self.log("[flow2] 未配置 Captcha Solver，跳过自动解题")
            return None
        try:
            self.log(f"[flow2] 调用 Captcha Solver 解题 ({sitekey[:20]}...)...")
            token = self.captcha.solve_turnstile(url, sitekey or TURNSTILE_SITEKEY)
            if token:
                self.log(f"[flow2] ✅ Solver 返回 token: {token[:50]}...")
            return token
        except Exception as e:
            self.log(f"[flow2] ⚠️ Captcha Solver 失败: {e}")
            return None

    def _build_auth_signup_url(self, callback_port: int) -> tuple[str, str]:
        nonce = str(uuid.uuid4())
        state_payload = {
            "returnTo": "/dashboard",
            "nonce": nonce,
            "flow": "cursor_browser_flow2",
        }
        state = json.dumps(state_payload, separators=(",", ":"))
        callback_url = f"http://127.0.0.1:{callback_port}{CURSOR_LOCAL_CALLBACK_PATH}"
        signup_url = (
            f"{AUTH}/sign-up"
            f"?client_id={CURSOR_AUTH_CLIENT_ID}"
            f"&redirect_uri={quote(callback_url, safe='')}"
            f"&state={quote(state, safe='')}"
        )
        return signup_url, state

    def _detect_state(self, page) -> str:
        token = _get_token_from_cookies(page)
        if token:
            return "done"

        url = page.url.lower()
        if _is_local_callback_url(url):
            return "callback"

        try:
            body = (page.inner_text("body") or "")[:3000].lower()
        except Exception:
            body = ""

        has_turnstile = _is_cf_full_block(page) or _is_turnstile_modal_visible(page)
        has_first_name = False
        has_last_name = False
        has_email = False
        has_password = False

        for sel, attr in [
            ('input[name="firstName"], input[name="first_name"]', 'has_first_name'),
            ('input[name="lastName"], input[name="last_name"]', 'has_last_name'),
            ('input[name="email"]', 'has_email'),
            ('input[type="password"]', 'has_password'),
        ]:
            try:
                el = page.query_selector(sel)
                visible = bool(el and el.is_visible())
            except Exception:
                visible = False
            if attr == 'has_first_name':
                has_first_name = visible
            elif attr == 'has_last_name':
                has_last_name = visible
            elif attr == 'has_email':
                has_email = visible
            elif attr == 'has_password':
                has_password = visible

        has_signup_markers = (
            'already have an account' in body
            or '/sign-up' in url
        )
        has_signin_markers = (
            'sign in' in body
            or "don't have an account" in body
            or 'forgot your password' in body
            or 'sign-in code' in body
            or '/password' in url
        )

        if has_password and ('forgot your password' in body or 'sign-in code' in body):
            return 'sign_in_password'

        if (has_first_name or has_last_name) and has_email:
            return 'sign_up_form'

        if has_email and has_signup_markers and not has_password:
            return 'sign_up_form'

        if has_email and has_signin_markers and not has_password:
            return 'sign_in_form'

        if has_password and 'verification' not in body:
            return 'password_form'

        if has_turnstile:
            return 'turnstile'

        if page.query_selector('input[type="tel"], input[autocomplete="tel"]'):
            return 'phone_form'

        otp_selectors = [
            'input[name="otp"]',
            'input[name="code"]',
            'input[autocomplete="one-time-code"]',
            'input[inputmode="numeric"]',
            'input[maxlength="1"]',
        ]
        for sel in otp_selectors:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    return 'otp_form'
            except Exception:
                pass

        if 'email-verification' in url or 'verify' in url:
            return 'otp_form'

        if 'dashboard' in url:
            return 'done'

        return 'unknown'

    def _log_state(self, page, state: str) -> None:
        try:
            body = (page.inner_text("body") or "")[:220].replace("\n", " ")
        except Exception:
            body = ""
        self.log(f"[flow2] 状态={state} url={page.url[:180]}")
        if body:
            self.log(f"[flow2] 页面片段: {body}")

    def _ensure_signup_context(self, page, signup_url: str) -> None:
        self.log("[flow2] 当前处于登录上下文，强制切回注册页")

        link_selectors = [
            'a[href*="sign-up"]',
            'button:has-text("Sign up")',
            'a:has-text("Sign up")',
            'text="Don\'t have an account? Sign up"',
        ]
        for sel in link_selectors:
            try:
                if sel.startswith('text='):
                    page.locator(sel[5:]).click(timeout=1500)
                else:
                    el = page.query_selector(sel)
                    if el and el.is_visible():
                        el.click()
                        time.sleep(2)
                        return
            except Exception:
                continue

        self.log("[flow2] 登录页未能可靠点击 Sign up，直接重新打开 sign-up URL")
        page.goto(signup_url, wait_until="domcontentloaded", timeout=FLOW2_PAGE_TIMEOUT * 1000)
        time.sleep(2)

    def _fill_signup_form(self, page, email: str) -> None:
        first = "Trae" + ''.join(random.choices(string.ascii_lowercase, k=4)).capitalize()
        last = "Flow" + ''.join(random.choices(string.ascii_lowercase, k=4)).capitalize()
        self.log(f"[flow2] 填写注册表单: {email}")

        for selectors, value in [
            ([
                'input[name="firstName"]',
                'input[name="first_name"]',
            ], first),
            ([
                'input[name="lastName"]',
                'input[name="last_name"]',
            ], last),
        ]:
            for sel in selectors:
                try:
                    el = page.query_selector(sel)
                    if el and el.is_visible():
                        el.fill(value)
                        time.sleep(0.2)
                        break
                except Exception:
                    continue

        email_input = page.query_selector('input[name="email"]')
        if not email_input or not email_input.is_visible():
            raise RuntimeError("[flow2] 未找到邮箱输入框")
        email_input.fill(email)
        time.sleep(0.4)

        if not _click_continue(page):
            self.log("[flow2] 未找到 Continue，尝试 Enter 提交")
            page.keyboard.press("Enter")
        time.sleep(2)

    def _handle_turnstile_stage(self, page) -> None:
        self.log("[flow2] 进入 Turnstile 处理阶段")

        if _is_cf_full_block(page):
            self.log("[flow2] 检测到 Cloudflare 全页拦截，等待清除")
            _wait_cf_full_block_clear(page, log_fn=self.log)
            time.sleep(2)
            return

        solved = _click_turnstile_in_iframe(page, self.log)
        if solved:
            time.sleep(3)
            return

        token = self._solve_turnstile(page.url, _get_turnstile_sitekey(page))
        if token:
            self.log("[flow2] 注入 Turnstile token")
            _inject_turnstile(page, token)
            time.sleep(2)
            _click_continue(page)
            time.sleep(3)
            return

        self.log("[flow2] 回退到通用 Turnstile 处理逻辑")
        _handle_turnstile(page, self.log, self._solve_turnstile)

    def _handle_password_stage(self, page, password: str) -> str:
        use_password = password or (
            ''.join(random.choices(string.ascii_uppercase, k=2))
            + ''.join(random.choices(string.digits, k=3))
            + ''.join(random.choices(string.ascii_lowercase, k=5))
            + '!'
        )
        self.log("[flow2] 检测到密码设置页，填写密码")
        filled = False
        for el in page.query_selector_all('input[type="password"]'):
            try:
                if el.is_visible():
                    el.fill(use_password)
                    time.sleep(0.2)
                    filled = True
            except Exception:
                continue
        if not filled:
            raise RuntimeError("[flow2] 密码页存在但未找到可填写的密码输入框")
        time.sleep(0.4)
        if not _click_continue(page):
            page.keyboard.press("Enter")
        time.sleep(2)
        return use_password

    def _handle_phone_stage(self, page) -> None:
        if not self.phone_callback:
            raise RuntimeError("[flow2] Cursor 注册进入手机号验证页，但未配置 phone_callback")

        phone_number = self.phone_callback()
        if not phone_number:
            raise RuntimeError("[flow2] phone_callback 未返回手机号")

        self.log(f"[flow2] 检测到手机号验证页，填写手机号: {str(phone_number)[:4]}****")
        phone_input = page.query_selector('input[type="tel"], input[autocomplete="tel"]')
        if not phone_input or not phone_input.is_visible():
            raise RuntimeError("[flow2] 手机号验证页未找到输入框")
        phone_input.fill(str(phone_number).strip())
        time.sleep(0.4)
        _click_continue(page)
        time.sleep(3)

        try:
            page.wait_for_selector(
                'input[autocomplete="one-time-code"], input[inputmode="numeric"], input[maxlength="1"]',
                timeout=30000,
            )
            sms_code = self.phone_callback()
            if sms_code:
                self.log(f"[flow2] 填写短信验证码: {sms_code}")
                for digit in str(sms_code).strip():
                    page.keyboard.press(digit)
                    time.sleep(0.1)
                time.sleep(1)
                page.keyboard.press("Enter")
                time.sleep(3)
        except Exception as e:
            self.log(f"[flow2] ⚠️ 等待短信验证码失败: {e}")

    def _handle_otp_stage(self, page) -> None:
        if not self.otp_callback:
            raise RuntimeError("[flow2] Cursor 注册需要邮箱验证码但未提供 otp_callback")

        self.log("[flow2] 检测到邮箱验证码页，等待 OTP")
        otp = self.otp_callback()
        if not otp:
            raise RuntimeError("[flow2] 未获取到邮箱验证码")
        self.log(f"[flow2] 验证码: {otp}")

        target = None
        for sel in [
            'input[name="otp"]',
            'input[name="code"]',
            'input[autocomplete="one-time-code"]',
            'input[inputmode="numeric"]',
            'input[maxlength="1"]',
        ]:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    target = el
                    break
            except Exception:
                continue

        if not target:
            raise RuntimeError("[flow2] OTP 页面已识别，但未找到可输入验证码的控件")

        try:
            target.click()
            time.sleep(0.2)
        except Exception:
            pass

        for digit in str(otp).strip():
            page.keyboard.press(digit)
            time.sleep(random.uniform(0.08, 0.18))
        time.sleep(1)
        page.keyboard.press("Enter")
        time.sleep(5)

    def _redeem_callback_code(self, page, callback_data: dict, original_state: str) -> bool:
        query = callback_data.get("query") or {}
        code = (query.get("code") or [""])[0]
        state = (query.get("state") or [original_state])[0] or original_state
        if not code:
            self.log("[flow2] localhost callback 已到达，但未发现 code 参数")
            return False

        redeem_url = f"{CURSOR}/api/auth/callback?code={quote(code, safe='')}&state={quote(state, safe='')}"
        self.log(f"[flow2] 收到 localhost callback，跳转 Cursor callback 兑换 token: {redeem_url[:180]}...")
        try:
            page.goto(redeem_url, wait_until="domcontentloaded", timeout=FLOW2_CALLBACK_TIMEOUT * 1000)
            time.sleep(4)
            return True
        except Exception as e:
            self.log(f"[flow2] ⚠️ 跳转 Cursor callback 兑换 token 失败: {e}")
            return False

    def run(self, email: str, password: str = "") -> dict:
        proxy = _build_proxy_config(self.proxy)
        launch_opts = {"headless": self.headless}
        if proxy:
            launch_opts["proxy"] = proxy

        server = None
        callback_port = None
        callback_state = ""

        try:
            server, callback_port = _start_cursor_auth_callback_server(0)
            signup_url, callback_state = self._build_auth_signup_url(callback_port)
            self.log(f"[flow2] 已启动 localhost callback server: 127.0.0.1:{callback_port}{CURSOR_LOCAL_CALLBACK_PATH}")
            self.log(f"[flow2] 打开 Cursor localhost callback 注册 URL: {signup_url[:220]}...")

            with Camoufox(**launch_opts) as browser:
                page = browser.new_page()

                page.add_init_script("""
(function() {
    var screenX = Math.floor(Math.random() * (1200 - 800 + 1)) + 800;
    var screenY = Math.floor(Math.random() * (600 - 400 + 1)) + 400;
    Object.defineProperty(MouseEvent.prototype, 'screenX', {
        get: function() { return this.clientX + screenX; },
        configurable: true
    });
    Object.defineProperty(MouseEvent.prototype, 'screenY', {
        get: function() { return this.clientY + screenY; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenX', {
        get: function() { return this.clientX + screenX; },
        configurable: true
    });
    Object.defineProperty(PointerEvent.prototype, 'screenY', {
        get: function() { return this.clientY + screenY; },
        configurable: true
    });
})();
""")

                page.goto(signup_url, wait_until="domcontentloaded", timeout=FLOW2_PAGE_TIMEOUT * 1000)

                deadline = time.time() + FLOW2_DEADLINE_SECONDS
                did_fill_signup = False
                did_otp = False
                effective_password = password or ""
                last_state = None
                callback_redeemed = False

                while time.time() < deadline:
                    token = _get_token_from_cookies(page)
                    if token:
                        break

                    callback_data = _CursorAuthCallbackHandler.callback_data
                    if callback_data and not callback_redeemed:
                        self.log(f"[flow2] ✅ 检测到 localhost callback: {callback_data.get('url', '')[:180]}")
                        callback_redeemed = self._redeem_callback_code(page, callback_data, callback_state)
                        time.sleep(2)
                        continue

                    state = self._detect_state(page)
                    if state != last_state:
                        self._log_state(page, state)
                        last_state = state

                    if state == "sign_in_form":
                        did_fill_signup = False
                        self._ensure_signup_context(page, signup_url)
                    elif state == "sign_in_password":
                        did_fill_signup = False
                        self._ensure_signup_context(page, signup_url)
                    elif state == "sign_up_form":
                        if not did_fill_signup:
                            self._fill_signup_form(page, email)
                            did_fill_signup = True
                        else:
                            has_turnstile_now = False
                            try:
                                has_turnstile_now = _is_cf_full_block(page) or _is_turnstile_modal_visible(page)
                            except Exception:
                                has_turnstile_now = False

                            if has_turnstile_now:
                                self.log("[flow2] 注册页表单已填写，但仍存在 Turnstile，先处理验证再继续")
                                self._handle_turnstile_stage(page)
                            else:
                                self.log("[flow2] 注册页表单已填写，继续推进到下一步")
                                _click_continue(page)
                                time.sleep(2)
                    elif state == "turnstile":
                        self._handle_turnstile_stage(page)
                    elif state == "password_form":
                        effective_password = self._handle_password_stage(page, effective_password)
                        _handle_turnstile(page, self.log, self._solve_turnstile)
                    elif state == "phone_form":
                        self._handle_phone_stage(page)
                    elif state == "otp_form":
                        if not did_otp:
                            self._handle_otp_stage(page)
                            did_otp = True
                        else:
                            time.sleep(2)
                    elif state == "callback":
                        callback_data = _CursorAuthCallbackHandler.callback_data
                        if callback_data and not callback_redeemed:
                            callback_redeemed = self._redeem_callback_code(page, callback_data, callback_state)
                        else:
                            self.log("[flow2] 页面已到 localhost，但 handler 尚未记录 query，稍候重试...")
                            time.sleep(1)
                    elif state == "done":
                        break
                    else:
                        self.log("[flow2] 暂未识别到明确阶段，等待页面继续变化...")
                        time.sleep(2)

                self.log("[flow2] 等待 WorkosCursorSessionToken")
                tok = _wait_for_token(page, timeout=60)
                if not tok:
                    callback_data = _CursorAuthCallbackHandler.callback_data
                    if callback_data and not callback_redeemed:
                        self.log("[flow2] 首轮未拿到 token，最后再尝试一次用 localhost callback 兑换")
                        callback_redeemed = self._redeem_callback_code(page, callback_data, callback_state)
                        tok = _wait_for_token(page, timeout=20)

                if not tok:
                    raise RuntimeError(f"[flow2] 未获取到 WorkosCursorSessionToken (url={page.url})")

                from platforms.cursor.switch import get_cursor_user_info

                user_info = get_cursor_user_info(tok) or {}
                resolved_email = user_info.get("email", email)
                self.log(f"[flow2] 注册成功: {resolved_email}")
                return {
                    "email": resolved_email,
                    "password": effective_password,
                    "token": tok,
                    "flow": "cursor_browser_flow2_local_callback",
                    "callback_port": callback_port,
                }
        finally:
            if server:
                _stop_cursor_auth_callback_server(server)
