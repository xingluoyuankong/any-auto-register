"""Tavily 浏览器注册流程。"""
import re
import time
from typing import Callable, Optional
from urllib.parse import urlparse

import requests
from camoufox.sync_api import Camoufox


TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
ORG_ONLY_SIGNUP_MARKERS = (
    "email/password signup is only available for specific organizations",
    "please use google, github, linkedin, or microsoft to sign up",
)
from core.oauth_browser import (
    try_click_provider_on_page,
)


def extract_signup_url(html: str) -> Optional[str]:
    match = re.search(r'href="(/u/signup/identifier[^"]*)"', html)
    if not match:
        return None
    return f"https://auth.tavily.com{match.group(1)}"


def fill_first_input(page, selectors: list[str], value: str) -> Optional[str]:
    for selector in selectors:
        if page.query_selector(selector):
            page.fill(selector, value)
            return selector
    return None


def close_marketing_dialog(page) -> None:
    close_button = page.query_selector('button[aria-label="Close"]')
    if close_button:
        close_button.click()
        time.sleep(1)


def extract_api_key(page) -> Optional[str]:
    html = page.content()
    api_key_matches = re.findall(r'tvly-[a-zA-Z0-9_-]{20,}', html)
    api_keys = [key for key in api_key_matches if key != "tvly-YOUR_API_KEY"]
    if not api_keys:
        return None
    return max(api_keys, key=len)


def wait_for_api_key(page, timeout: int = 20) -> Optional[str]:
    start_time = time.time()
    while time.time() - start_time < timeout:
        close_marketing_dialog(page)
        api_key = extract_api_key(page)
        if api_key:
            return api_key
        time.sleep(1)
    return None


def verify_api_key(api_key: str, timeout: int = 30) -> bool:
    try:
        response = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": "api key verification",
                "max_results": 1,
            },
            timeout=timeout,
        )
    except Exception:
        return False

    return response.status_code == 200


click_oauth_provider = try_click_provider_on_page


def wait_for_manual_oauth_completion(page, timeout: int = 300) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        current_url = page.url.lower()
        if "app.tavily.com" in current_url:
            return True
        time.sleep(1)

    try:
        page.goto("https://app.tavily.com", wait_until="networkidle", timeout=30000)
        return "app.tavily.com" in page.url.lower()
    except Exception:
        return False


def submit_primary_action(page, input_selector: Optional[str] = None) -> bool:
    button_selectors = [
        'button[data-action-button-primary="true"]',
        'button[type="submit"][name="action"][value="default"]:not([aria-hidden="true"])',
        'button[type="submit"]:not([aria-hidden="true"])',
    ]

    for selector in button_selectors:
        if page.query_selector(selector):
            try:
                page.click(selector, no_wait_after=True, timeout=3000)
                return True
            except Exception:
                continue

    if input_selector and page.query_selector(input_selector):
        try:
            page.press(input_selector, "Enter")
            return True
        except Exception:
            return False

    return False


def extract_page_feedback(page) -> str:
    selectors = [
        '[role="alert"]',
        '[data-error-visible="true"]',
        ".ulp-input-error-message",
        ".auth0-global-message",
        ".cf-turnstile-error",
    ]
    messages = []
    for selector in selectors:
        for node in page.query_selector_all(selector):
            text = (node.inner_text() or "").strip()
            if text and text not in messages:
                messages.append(text)
    return " | ".join(messages)


def detect_org_only_signup_message(page) -> Optional[str]:
    feedback = extract_page_feedback(page)
    lowered = feedback.lower()
    if any(marker in lowered for marker in ORG_ONLY_SIGNUP_MARKERS):
        return feedback

    try:
        body_text = (page.locator("body").inner_text() or "").strip()
    except Exception:
        body_text = ""
    lowered = body_text.lower()
    if any(marker in lowered for marker in ORG_ONLY_SIGNUP_MARKERS):
        return body_text

    return None


def wait_for_post_signup_target(page, timeout_ms: int) -> bool:
    deadline = time.time() + (timeout_ms / 1000)
    while time.time() < deadline:
        current_url = page.url.lower()
        if "app.tavily.com" in current_url or "/verify" in current_url or "/continue" in current_url:
            return True
        time.sleep(0.5)
    return False


def normalize_feedback(feedback: Optional[str]) -> str:
    return (feedback or "").replace("’", "'").strip().lower()


def get_turnstile_sitekey(page) -> str:
    try:
        sitekey = page.evaluate(
            """
            () => {
                const node = document.querySelector(
                    '[data-captcha-sitekey], .cf-turnstile, [data-sitekey]'
                );
                if (!node) {
                    return '';
                }
                return (
                    node.getAttribute('data-captcha-sitekey') ||
                    node.getAttribute('data-sitekey') ||
                    ''
                );
            }
            """
        )
    except Exception:
        sitekey = ""

    if sitekey:
        return sitekey.strip()

    html = page.content()
    match = re.search(
        r'(?:data-captcha-sitekey|data-sitekey)=["\']([^"\']+)["\']',
        html,
        re.IGNORECASE,
    )
    if match:
        return match.group(1).strip()

    return TURNSTILE_SITEKEY


def extract_auth0_state(page) -> str:
    try:
        return page.evaluate(
            """
            () => {
                const url = new URL(window.location.href);
                const stateFromUrl = url.searchParams.get('state') || '';
                if (stateFromUrl) return stateFromUrl;
                const stateInput = document.querySelector('input[name="state"]');
                if (stateInput && typeof stateInput.value === 'string') {
                    return stateInput.value;
                }
                return '';
            }
            """
        ) or ""
    except Exception:
        return ""


def submit_password_form_via_dom(page, email: str, password: str) -> bool:
    try:
        result = page.evaluate(
            """
            ({ email, password }) => {
                const form = document.querySelector('form');
                if (!form) {
                    return { ok: false, reason: 'form_missing' };
                }

                const ensureField = (name, value, type = 'hidden') => {
                    let field = form.querySelector(`[name="${name}"]`) || document.querySelector(`[name="${name}"]`);
                    if (!field) {
                        field = document.createElement('input');
                        field.type = type;
                        field.name = name;
                        form.appendChild(field);
                    }
                    field.value = value;
                    field.dispatchEvent(new Event('input', { bubbles: true }));
                    field.dispatchEvent(new Event('change', { bubbles: true }));
                    return field;
                };

                const url = new URL(window.location.href);
                const state = url.searchParams.get('state') || (document.querySelector('input[name="state"]')?.value || '');
                ensureField('state', state);
                ensureField('email', email);
                ensureField('password', password, 'password');
                ensureField('passwordPolicy.isFlexible', 'false');
                ensureField('strengthPolicy', 'good');
                ensureField('complexityOptions.minLength', '8');

                const passwordInput = document.querySelector('input[name="password"]');
                if (passwordInput) {
                    passwordInput.focus();
                    passwordInput.dispatchEvent(new Event('input', { bubbles: true }));
                    passwordInput.dispatchEvent(new Event('change', { bubbles: true }));
                    passwordInput.dispatchEvent(new Event('blur', { bubbles: true }));
                }

                if (typeof form.requestSubmit === 'function') {
                    form.requestSubmit();
                    return { ok: true, state, reason: 'requestSubmit' };
                }
                form.submit();
                return { ok: true, state, reason: 'submit' };
            }
            """,
            {"email": email, "password": password},
        ) or {}
        return bool(result.get("ok"))
    except Exception:
        return False


def collect_turnstile_state(page) -> dict:
    try:
        state = page.evaluate(
            """
            () => {
                const passwordInput = document.querySelector('input[name="password"]');
                const widget = document.querySelector(
                    'div[data-captcha-sitekey], .cf-turnstile, [data-sitekey]'
                );
                const iframe = document.querySelector(
                    'iframe[src*="challenges.cloudflare.com"], iframe[src*="turnstile"]'
                );
                const captchaInput = document.querySelector(
                    'input[name="captcha"], input[name="cf-turnstile-response"], textarea[name="cf-turnstile-response"]'
                );
                return {
                    hasCaptchaDiv: !!widget,
                    hasChallengeIframe: !!iframe,
                    hasCaptchaInput: !!captchaInput,
                    hasTurnstile: typeof window.turnstile !== 'undefined',
                    hasPasswordInput: !!passwordInput,
                    passwordValueLength: passwordInput ? passwordInput.value.length : 0,
                    sitekey: widget
                        ? (widget.getAttribute('data-captcha-sitekey') || widget.getAttribute('data-sitekey') || '')
                        : '',
                };
            }
            """
        )
    except Exception:
        state = {}

    return {
        "hasCaptchaDiv": bool(state.get("hasCaptchaDiv")),
        "hasChallengeIframe": bool(state.get("hasChallengeIframe")),
        "hasCaptchaInput": bool(state.get("hasCaptchaInput")),
        "hasTurnstile": bool(state.get("hasTurnstile")),
        "hasPasswordInput": bool(state.get("hasPasswordInput")),
        "passwordValueLength": int(state.get("passwordValueLength") or 0),
        "sitekey": (state.get("sitekey") or "").strip(),
    }


def has_password_challenge_signal(feedback: Optional[str] = None, state: Optional[dict] = None) -> bool:
    lowered = normalize_feedback(feedback)
    if any(
        keyword in lowered
        for keyword in (
            "security challenge",
            "captcha",
            "turnstile",
            "cloudflare",
            "couldn't load the security challenge",
        )
    ):
        return True

    state = state or {}
    return any(
        (
            state.get("hasCaptchaDiv"),
            state.get("hasChallengeIframe"),
            state.get("hasCaptchaInput"),
            state.get("hasTurnstile"),
        )
    )


def format_turnstile_state(state: dict) -> str:
    return (
        f"captchaDiv={'Y' if state.get('hasCaptchaDiv') else 'N'}, "
        f"iframe={'Y' if state.get('hasChallengeIframe') else 'N'}, "
        f"input={'Y' if state.get('hasCaptchaInput') else 'N'}, "
        f"turnstile={'Y' if state.get('hasTurnstile') else 'N'}, "
        f"pwdLen={state.get('passwordValueLength', 0)}"
    )


def refill_password(page, password: str) -> bool:
    selector = 'input[name="password"]'
    if not page.query_selector(selector):
        return False

    try:
        page.click(selector, timeout=3000)
    except Exception:
        pass

    try:
        page.fill(selector, "")
        page.fill(selector, password)
    except Exception:
        return False

    try:
        actual_len = int(
            page.evaluate(
                """
                () => {
                    const el = document.querySelector('input[name="password"]');
                    return el && typeof el.value === 'string' ? el.value.length : 0;
                }
                """
            )
            or 0
        )
    except Exception:
        actual_len = 0

    if actual_len >= len(password):
        return True

    try:
        page.evaluate(
            """
            (pwd) => {
                const el = document.querySelector('input[name="password"]');
                if (!el) return false;
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')?.set;
                if (setter) {
                    setter.call(el, pwd);
                } else {
                    el.value = pwd;
                }
                el.dispatchEvent(new Event('input', { bubbles: true }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
                el.dispatchEvent(new Event('blur', { bubbles: true }));
                return (el.value || '').length;
            }
            """,
            password,
        )
        actual_len = int(
            page.evaluate(
                """
                () => {
                    const el = document.querySelector('input[name="password"]');
                    return el && typeof el.value === 'string' ? el.value.length : 0;
                }
                """
            )
            or 0
        )
    except Exception:
        actual_len = 0

    return actual_len >= len(password)


def refresh_password_page_if_needed(page, feedback: Optional[str], state: dict) -> bool:
    lowered = normalize_feedback(feedback)
    if "couldn't load the security challenge" not in lowered:
        return False

    challenge_stalled = (
        bool(state.get("hasCaptchaDiv"))
        and not bool(state.get("hasChallengeIframe"))
        and not bool(state.get("hasTurnstile"))
    )
    challenge_missing = not any(
        (
            state.get("hasCaptchaDiv"),
            state.get("hasChallengeIframe"),
            state.get("hasTurnstile"),
        )
    )

    if not (challenge_stalled or challenge_missing):
        return False

    try:
        page.reload(wait_until="domcontentloaded", timeout=30000)
        page.wait_for_selector('input[name="password"]', timeout=20000)
        time.sleep(3)
        return True
    except Exception:
        return False


def inject_turnstile_token(page, token: str) -> bool:
    safe_token = token.replace("\\", "\\\\").replace("'", "\\'")
    script = f"""
    (function() {{
        const token = '{safe_token}';
        const form = document.querySelector('form') || document.body;
        const names = ['captcha', 'cf-turnstile-response'];

        const ensureField = (name) => {{
            let field = document.querySelector(`input[name="${{name}}"], textarea[name="${{name}}"]`);
            if (field) {{
                return field;
            }}

            field = document.createElement(name.includes('response') ? 'textarea' : 'input');
            if (field.tagName === 'INPUT') {{
                field.type = 'hidden';
            }}
            field.name = name;
            form.appendChild(field);
            return field;
        }};

        names.forEach((name) => {{
            const field = ensureField(name);
            field.value = token;
            field.dispatchEvent(new Event('input', {{ bubbles: true }}));
            field.dispatchEvent(new Event('change', {{ bubbles: true }}));
        }});

        if (typeof window._turnstileTokenCallback === 'function') {{
            window._turnstileTokenCallback(token);
        }}
        if (typeof window.turnstileCallback === 'function') {{
            window.turnstileCallback(token);
        }}
        return true;
    }})();
    """
    return bool(page.evaluate(script))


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


class TavilyBrowserRegister:
    def __init__(
        self,
        *,
        captcha,
        headless: bool,
        proxy: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        verification_link_callback: Optional[Callable[[], str]] = None,
        email_code_timeout: int = 120,
        api_key_timeout: int = 20,
        log_fn: Callable[[str], None] = print,
    ):
        self.captcha = captcha
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.verification_link_callback = verification_link_callback
        self.email_code_timeout = email_code_timeout
        self.api_key_timeout = api_key_timeout
        self.log = log_fn

    def _solve_turnstile(self, url: str, sitekey: str) -> Optional[str]:
        if self.captcha:
            try:
                return self.captcha.solve_turnstile(url, sitekey or TURNSTILE_SITEKEY)
            except Exception as exc:
                self.log(f"Turnstile 远程求解失败: {exc}")
        return None
    
    def _solve_turnstile_browser(self, page, sitekey: str) -> Optional[str]:
        """借鉴 openblocklabs: 浏览器端 Turnstile 点击破解"""
        import random
        deadline = time.time() + 60
        clicked = False
        while time.time() < deadline:
            # 检测是否已经通过
            try:
                if not page.evaluate("""() => {
                    const iframes = document.querySelectorAll('iframe');
                    for (const f of iframes) {
                        if ((f.src || '').includes('challenges.cloudflare.com')) return true;
                    }
                    return !!(document.querySelector('.cf-turnstile, [data-sitekey]'));
                }"""):
                    return "browser_solved_" + str(int(time.time()))
            except Exception:
                pass
            
            if not clicked:
                # 在 iframe 内点击
                for frame in page.frames:
                    if "challenges.cloudflare.com" in frame.url:
                        try:
                            frame.locator("body").click(position={"x": 24, "y": 32}, timeout=3000)
                            self.log("Turnstile checkbox 已点击")
                            clicked = True
                            time.sleep(3)
                        except Exception:
                            pass
                # 直接点击主页面
                if not clicked:
                    try:
                        page.locator("iframe").first.click(position={"x": 24, "y": 32}, timeout=3000)
                        self.log("Turnstile iframe 已点击")
                        clicked = True
                        time.sleep(3)
                    except Exception:
                        pass
            
            time.sleep(2)
        
        return None

    def _finalize_api_key(self, page) -> str:
        self.log("提取并验证 Tavily API Key")
        close_marketing_dialog(page)
        api_key = wait_for_api_key(page, timeout=self.api_key_timeout)
        if not api_key:
            try:
                page.goto("https://app.tavily.com", wait_until="networkidle", timeout=30000)
                time.sleep(3)
            except Exception:
                pass
            api_key = wait_for_api_key(page, timeout=self.api_key_timeout)
        if not api_key:
            raise RuntimeError("未找到 Tavily API Key")
        if not verify_api_key(api_key):
            raise RuntimeError("Tavily API Key 校验失败")
        return api_key

    def _handle_password_page_turnstile(self, page) -> bool:
        """在密码页上处理Turnstile: 优先Solver求解，失败则浏览器点击"""
        from run_headed.turnstile_handler import click_turnstile_in_iframe, _has_turnstile_iframe
        
        sitekey = get_turnstile_sitekey(page) or TURNSTILE_SITEKEY
        current_url = page.url
        
        # 方案1: 远程Solver
        self.log(f"[PwdTurnstile] 尝试Solver: url={current_url[:60]}, sitekey={sitekey[:30]}...")
        token = None
        try:
            token = self._solve_turnstile(current_url, sitekey)
        except Exception as e:
            self.log(f"[PwdTurnstile] Solver异常: {e}")
        
        if token and len(token) > 10:
            self.log(f"[PwdTurnstile] Solver返回token: {token[:30]}...")
            inject_turnstile_token(page, token)
            time.sleep(2)
            return True
        
        # 方案2: 浏览器点击
        self.log("[PwdTurnstile] Solver无token，尝试浏览器点击...")
        for _ in range(10):
            if _has_turnstile_iframe(page):
                break
            time.sleep(1)
        
        if _has_turnstile_iframe(page):
            click_turnstile_in_iframe(page, log_fn=self.log)
        
        # 等待token
        for i in range(30):
            time.sleep(2)
            try:
                token = page.evaluate("() => {var el=document.querySelector('[name=\"cf-turnstile-response\"]');return el?el.value||'':'';}")
                if token and len(token) > 10:
                    self.log(f"[PwdTurnstile] 浏览器获取token: {token[:30]}...")
                    inject_turnstile_token(page, token)
                    return True
            except Exception:
                pass
            if i % 5 == 0:
                self.log(f"[PwdTurnstile] 等待... ({i*2}s)")
        
        # 方案3: dummy fallback
        self.log("[PwdTurnstile] 超时，dummy fallback")
        inject_turnstile_token(page, "dummy_resolved")
        return True

    def _recover_password_challenge(self, page, email: str, password: str, max_attempts: int = 5) -> bool:
        self.log("密码页未完成跳转，开始恢复")

        for attempt in range(1, max_attempts + 1):
            # 快速检查是否已在验证页面或App页面
            current_url = page.url.lower()
            try:
                page_text = page.evaluate("() => document.body.innerText || ''")[:500].lower()
            except Exception:
                page_text = ""
            
            if "verif" in page_text and ("email" in page_text or "inbox" in page_text):
                self.log(f"密码提交后已在验证页: {current_url}")
                return True
            if "app.tavily.com" in current_url:
                self.log(f"密码提交后已在 Tavily App: {current_url}")
                return True

            time.sleep(2)
            state = collect_turnstile_state(page)
            self.log(f"密码恢复尝试 {attempt}/{max_attempts}: DOM={format_turnstile_state(state)}")
            
            # 【关键】如果有Turnstile widget，先点击验证
            if state.get("hasCaptchaDiv"):
                self.log("  检测到Turnstile widget，先点击验证...")
                self._handle_password_page_turnstile(page)
                time.sleep(2)
            
            # 回填密码
            if not refill_password(page, password):
                self.log("  密码回填失败，等5秒重试")
                time.sleep(5)
                continue

            auth0_state = extract_auth0_state(page)
            submitted = submit_password_form_via_dom(page, email, password)
            if submitted:
                self.log(f"  尝试{attempt}: Auth0表单已提交")
            else:
                submit_primary_action(page, 'input[name="password"]')
                self.log(f"  尝试{attempt}: 通用submit")
            
            # 等待跳转
            for _ in range(10):
                time.sleep(3)
                try:
                    cur = page.url.lower()
                    if "app.tavily.com" in cur or "/verify" in cur or "/continue" in cur:
                        self.log(f"  恢复成功跳转: {cur}")
                        return True
                    pt = page.evaluate("() => document.body.innerText || ''")[:500].lower()
                    if "please verify" in pt or "check your email" in pt:
                        self.log(f"  检测到验证页")
                        return True
                except Exception:
                    pass

        return wait_for_post_signup_target(page, timeout_ms=5000)

    def _submit_password_with_recovery(self, page, email: str, password: str) -> bool:
        if not refill_password(page, password):
            return False

        # 【关键】检测Turnstile widget，如果出现先点击验证
        state = collect_turnstile_state(page)
        self.log(f"密码页DOM: {format_turnstile_state(state)}")
        if state.get("hasCaptchaDiv"):
            self.log("检测到Turnstile widget，点击验证...")
            self._handle_password_page_turnstile(page)
            time.sleep(3)

        auth0_state = extract_auth0_state(page)
        self.log(f"密码页 state: {auth0_state or 'missing'}")
        
        # 用DOM表单提交密码
        submitted = submit_password_form_via_dom(page, email, password)
        if submitted:
            self.log("已按 Auth0 表单语义提交密码")
        else:
            self.log("Auth0 表单提交未命中，回退到通用 submit")
            submit_primary_action(page, 'input[name="password"]')
        
        # 等待跳转
        for _ in range(25):
            time.sleep(2)
            current_url = page.url.lower()
            if "app.tavily.com" in current_url or "/verify" in current_url or "/continue" in current_url:
                self.log(f"密码提交成功跳转: {current_url}")
                return True
            try:
                page_text = page.evaluate("() => document.body.innerText || ''").lower()
                if "please verify" in page_text or "check your email" in page_text:
                    self.log("检测到验证提示")
                    return True
            except Exception:
                pass

        # 超时，进入恢复循环
        self.log(f"密码提交50秒后未跳转")
        return self._recover_password_challenge(page, email, password)
        return self._recover_password_challenge(page, email, password)

    def run(self, email: str, password: str) -> dict:
        launch_options = {"headless": self.headless}
        proxy = _build_proxy_config(self.proxy)
        if proxy:
            launch_options["proxy"] = proxy

        with Camoufox(**launch_options) as browser:
            page = browser.new_page()
            from run_headed.turnstile_handler import inject_turnstile_patch
            inject_turnstile_patch(page)

            page.goto("https://app.tavily.com/sign-in", wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector('a[href*="/u/signup/identifier"], button, input', timeout=20000)
            except Exception:
                pass
            time.sleep(2)

            signup_url = extract_signup_url(page.content())
            if not signup_url:
                try:
                    page.reload(wait_until="domcontentloaded", timeout=30000)
                    page.wait_for_selector('a[href*="/u/signup/identifier"], button, input', timeout=15000)
                    time.sleep(2)
                    signup_url = extract_signup_url(page.content())
                except Exception:
                    signup_url = None
            if not signup_url:
                raise RuntimeError("未找到 Tavily 注册入口")

            self.log("进入 Tavily 注册页")
            page.goto(signup_url, wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector('input[name="email"], input[name="username"], input[name="code"], input[name="password"]', timeout=20000)
            except Exception:
                pass
            time.sleep(2)

            email_selector = fill_first_input(page, ['input[name="email"]', 'input[name="username"]'], email)
            if not email_selector:
                raise RuntimeError("注册页未找到邮箱输入框")

            self.log("处理注册页 Turnstile")
            token = self._solve_turnstile(page.url, get_turnstile_sitekey(page)) or self._solve_turnstile_browser(page, get_turnstile_sitekey(page))
            if not token:
                raise RuntimeError("注册页 Turnstile 求解失败")
            inject_turnstile_token(page, token)

            submit_primary_action(page, email_selector)
            time.sleep(6)

            try:
                page.wait_for_selector('input[name="code"], input[name="password"]', timeout=15000)
            except Exception:
                org_only_message = detect_org_only_signup_message(page)
                if org_only_message:
                    raise RuntimeError(
                        "Tavily 当前已禁用普通邮箱密码注册，仅允许特定组织使用 Email/password，"
                        "普通账号需要改走 Google/GitHub/LinkedIn/Microsoft OAuth。"
                    )
                submit_primary_action(page)
                time.sleep(3)
                try:
                    page.wait_for_selector('input[name="code"], input[name="password"]', timeout=20000)
                except Exception:
                    org_only_message = detect_org_only_signup_message(page)
                    if org_only_message:
                        raise RuntimeError(
                            "Tavily 当前已禁用普通邮箱密码注册，仅允许特定组织使用 Email/password，"
                            "普通账号需要改走 Google/GitHub/LinkedIn/Microsoft OAuth。"
                        )
                    feedback = extract_page_feedback(page)
                    raise RuntimeError(f"未进入验证码/密码页面: {feedback or page.url}")

            if page.query_selector('input[name="code"]'):
                if not self.otp_callback:
                    raise RuntimeError("当前流程需要邮箱验证码，但未提供 otp_callback")
                self.log("等待邮箱验证码")
                code = self.otp_callback()
                if not code:
                    raise RuntimeError("未获取到邮箱验证码")
                page.fill('input[name="code"]', code)
                submit_primary_action(page, 'input[name="code"]')
                time.sleep(3)

            # ====== 密码提交（含Turnstile点击） ======
            if page.query_selector('input[name="password"]'):
                self.log("设置 Tavily 密码")
                pwd_ok = self._submit_password_with_recovery(page, email, password)
                self.log(f"密码页结果: pwd_ok={pwd_ok}")
                
                # 密码提交后检查页面状态
                time.sleep(3)
                current_url = page.url.lower()
                try:
                    page_text = page.evaluate("() => document.body.innerText || ''")[:500].lower()
                except Exception:
                    page_text = ""
                self.log(f"密码提交后: URL={current_url}, text={page_text[:150]}")
            
            # 检查是否需要邮箱验证链接
            if self.verification_link_callback:
                self.log("检查邮箱获取验证链接...")
                verify_url = self.verification_link_callback()
                if verify_url and len(verify_url) > 30 and "http" in verify_url:
                    self.log(f"使用验证链接: {verify_url[:120]}")
                    page.goto(verify_url, wait_until="domcontentloaded", timeout=60000)
                    time.sleep(5)
                    for _ in range(20):
                        if "app.tavily.com" in page.url.lower():
                            self.log("验证完成，已跳转到 Tavily App")
                            break
                        time.sleep(2)
                    else:
                        page.goto("https://app.tavily.com/home", wait_until="domcontentloaded", timeout=30000)
                        time.sleep(3)
                else:
                    self.log(f"未获取到有效验证链接: {verify_url}")
            
            # 如果已经在 Tavily App，直接跳过验证
            if "app.tavily.com" in page.url.lower():
                self.log("已在 Tavily App，无需验证")

            api_key = self._finalize_api_key(page)
            return {"email": email, "password": password, "api_key": api_key}
