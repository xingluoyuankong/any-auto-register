"""Tavily 注册协议核心实现 (Auth0 流程)"""
import re, json, secrets, hashlib, base64, urllib.parse
from typing import Optional, Callable

AUTH0_CLIENT_ID   = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
AUTH0_BASE        = "https://auth.tavily.com"
APP_BASE          = "https://app.tavily.com"
REDIRECT_URI      = "https://app.tavily.com/api/auth/callback"
TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"


class TavilyRegister:
    def __init__(self, executor, captcha, log_fn: Callable = print):
        self.ex = executor
        self.captcha = captcha
        self.log = log_fn

    def step1_authorize(self) -> str:
        """GET /authorize → 返回 state"""
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(43)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        state_val = base64.urlsafe_b64encode(
            json.dumps({"returnTo": f"{APP_BASE}/home"}).encode()
        ).rstrip(b'=').decode()
        params = {
            "client_id": AUTH0_CLIENT_ID, "scope": "openid profile email",
            "response_type": "code", "redirect_uri": REDIRECT_URI,
            "nonce": nonce, "state": state_val,
            "screen_hint": "signup", "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        r = self.ex.get(f"{AUTH0_BASE}/authorize", params=params)
        loc = r.headers.get("location", "")
        content = r.text
        self.log(f"  [step1] HTTP {r.status_code} | len={len(content)}")
        
        # 1) 从 redirect location
        if loc and 'state=' in loc:
            m = re.search(r'[?&]state=([^&"\']+)', loc)
            if m:
                state = urllib.parse.unquote(m.group(1))
                self.log(f"  [step1] state从redirect: {state[:30]}...")
                return state
        
        # 2) Auth0 ULP JSON config: window.__config = {..., "state": "xxx", ...}
        m = re.search(r'"state"\s*:\s*"([^"]+)"', content)
        if m:
            state = urllib.parse.unquote(m.group(1))
            self.log(f"  [step1] state从JSON config: {state[:30]}...")
            return state
        
        # 3) 任何 HTML 中的 state 参数
        m = re.search(r'[?&]state=([a-zA-Z0-9_\-%]+)', content)
        if m:
            state = urllib.parse.unquote(m.group(1))
            self.log(f"  [step1] state从HTML参数: {state[:30]}...")
            return state
        
        self.log(f"  [step1] ⚠️ 无法提取state! 搜索内容前800字: {content[:800]}")
        return state_val

    def step2_solve_captcha(self) -> str:
        self.log("获取 Turnstile token...")
        token = self.captcha.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        self.log(f"Turnstile token获取: {'成功' if token else '失败'} | 前30字: {(token or '')[:30]}")
        return token

    def step3_submit_email(self, email: str, state: str, captcha_token: str) -> str:
        self.log(f"提交邮箱: {email}")
        self.log(f"  captcha_token前30字: {captcha_token[:30] if captcha_token else '空'}")
        r = self.ex.post(
            f"{AUTH0_BASE}/u/signup/identifier",
            params={"state": state},
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "auth0-client": "eyJuYW1lIjoiYXV0aDAuanMiLCJ2ZXJzaW9uIjoiOS4yMy4wIn0=",
                "origin": AUTH0_BASE,
                "referer": f"{AUTH0_BASE}/u/login?state={state}",
            },
            data={"state": state, "email": email, "captcha": captcha_token},
        )
        loc = r.headers.get("location", "")
        body_short = r.text[:500]
        self.log(f"  [step3] HTTP {r.status_code} | location: {(loc or '无')[:200]}")
        self.log(f"  [step3] body前300字: {body_short[:300]}")
        if r.status_code >= 400:
            self.log(f"  [step3] ⚠️ 完整响应: {r.text[:800]}")
        m = re.search(r'[?&]state=([^&]+)', loc)
        return urllib.parse.unquote(m.group(1)) if m else state

    def step4_submit_otp(self, otp: str, challenge_state: str) -> str:
        self.log(f"提交验证码: {otp}")
        r = self.ex.post(
            f"{AUTH0_BASE}/u/email-identifier/challenge",
            params={"state": challenge_state},
            data={"state": challenge_state, "code": otp},
        )
        loc = r.headers.get("location", "")
        self.log(f"  [step4] HTTP {r.status_code} | location: {(loc or '无')[:200]} | body前200字: {r.text[:200]}")
        m = re.search(r'[?&]state=([^&]+)', loc)
        return urllib.parse.unquote(m.group(1)) if m else challenge_state

    def step5_submit_password(self, email: str, password: str, pw_state: str) -> str:
        self.log("设置密码...")
        r = self.ex.post(
            f"{AUTH0_BASE}/u/signup/password",
            params={"state": pw_state},
            data={"state": pw_state, "email": email, "password": password,
                  "passwordPolicy.isFlexible": "false",
                  "strengthPolicy": "good", "complexityOptions.minLength": "8"},
        )
        loc = r.headers.get("location", "")
        m = re.search(r'[?&]state=([^&]+)', loc)
        return urllib.parse.unquote(m.group(1)) if m else pw_state

    def step6_resume_and_get_key(self, resume_state: str) -> str:
        self.log("完成授权流程...")
        self.ex.get(f"{AUTH0_BASE}/authorize/resume", params={"state": resume_state})
        r = self.ex.get(f"{APP_BASE}/api/keys", headers={"accept": "application/json"})
        try:
            keys = r.json()
            if keys and isinstance(keys, list):
                return keys[0].get("key", "")
        except Exception:
            pass
        return ""
