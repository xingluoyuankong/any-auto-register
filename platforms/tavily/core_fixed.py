"""Tavily 注册协议核心实现 (Auth0 流程) - 修复版"""
import re, json, secrets, hashlib, base64, urllib.parse
from typing import Optional, Callable

AUTH0_CLIENT_ID   = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
AUTH0_BASE        = "https://auth.tavily.com"
APP_BASE          = "https://app.tavily.com"
REDIRECT_URI      = "https://app.tavily.com/api/auth/callback"
TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"


class TavilyRegisterFixed:
    def __init__(self, executor, captcha, log_fn: Callable = print):
        self.ex = executor
        self.captcha = captcha
        self.log = log_fn
        self.session_cookies = {}  # 存储会话cookies

    def step1_authorize(self) -> str:
        """GET /authorize → 返回 state，正确处理重定向"""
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
        
        self.log(f"Step 1: 发起授权请求...")
        r = self.ex.get(f"{AUTH0_BASE}/authorize", params=params)
        
        # 保存cookies
        if hasattr(r, 'cookies'):
            self.session_cookies.update(r.cookies)
        
        # 检查重定向
        location = r.headers.get("location", "")
        if location and location.startswith("http"):
            self.log(f"Step 1: 收到重定向到: {location}")
            # 跟随重定向
            r2 = self.ex.get(location)
            if hasattr(r2, 'cookies'):
                self.session_cookies.update(r2.cookies)
            
            # 从重定向URL中提取state
            m = re.search(r'[?&]state=([^&]+)', location)
            if m:
                state = urllib.parse.unquote(m.group(1))
                self.log(f"Step 1: 从重定向提取state: {state[:30]}...")
                return state
        
        # 如果没有重定向，尝试从响应中提取state
        m = re.search(r'[?&]state=([^&]+)', r.headers.get("location", "") or str(r.text[:500]))
        if m:
            state = urllib.parse.unquote(m.group(1))
            self.log(f"Step 1: 从响应提取state: {state[:30]}...")
            return state
        
        # 使用默认state
        self.log(f"Step 1: 使用默认state: {state_val[:30]}...")
        return state_val

    def step2_solve_captcha(self) -> str:
        """解决验证码"""
        self.log("Step 2: 获取 Turnstile token...")
        token = self.captcha.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        self.log("Step 2: Turnstile OK")
        return token

    def step3_submit_email(self, email: str, state: str, captcha_token: str) -> str:
        """提交邮箱 - 修复版"""
        self.log(f"Step 3: 提交邮箱: {email}")
        
        # 构建请求，确保包含会话cookies
        headers = {}
        if self.session_cookies:
            # 如果执行器支持cookie设置
            if hasattr(self.ex, 'session'):
                self.ex.session.cookies.update(self.session_cookies)
        
        r = self.ex.post(
            f"{AUTH0_BASE}/u/signup/identifier",
            params={"state": state},
            data={"state": state, "email": email, "captcha": captcha_token},
            headers=headers
        )
        
        # 更新cookies
        if hasattr(r, 'cookies'):
            self.session_cookies.update(r.cookies)
        
        self.log(f"Step 3: 响应状态码: {r.status_code}")
        
        # 检查响应
        if r.status_code == 400:
            self.log(f"Step 3: 响应内容: {r.text[:200]}...")
            # 如果是会话错误，尝试重新获取state
            if "session" in r.text.lower() or "invalid_request" in r.text.lower():
                self.log("Step 3: 检测到会话问题，尝试重新获取state...")
                new_state = self.step1_authorize()
                # 重新提交邮箱
                self.log("Step 3: 使用新state重新提交邮箱...")
                r2 = self.ex.post(
                    f"{AUTH0_BASE}/u/signup/identifier",
                    params={"state": new_state},
                    data={"state": new_state, "email": email, "captcha": captcha_token}
                )
                if r2.status_code == 200 or r2.status_code == 302:
                    r = r2
                    state = new_state
                    self.log("Step 3: 重新提交成功")
        
        # 提取下一个state
        loc = r.headers.get("location", "")
        if loc:
            self.log(f"Step 3: 收到重定向: {loc}")
            m = re.search(r'[?&]state=([^&]+)', loc)
            if m:
                next_state = urllib.parse.unquote(m.group(1))
                self.log(f"Step 3: 提取下一个state: {next_state[:30]}...")
                return next_state
        
        # 如果没有重定向，返回原state
        self.log("Step 3: 未收到重定向，返回原state")
        return state

    def step4_submit_otp(self, otp: str, challenge_state: str) -> str:
        """提交OTP"""
        self.log("Step 4: 提交验证码...")
        
        # 确保包含会话cookies
        if hasattr(self.ex, 'session') and self.session_cookies:
            self.ex.session.cookies.update(self.session_cookies)
        
        r = self.ex.post(
            f"{AUTH0_BASE}/u/email-identifier/challenge",
            params={"state": challenge_state},
            data={"state": challenge_state, "code": otp},
        )
        
        # 更新cookies
        if hasattr(r, 'cookies'):
            self.session_cookies.update(r.cookies)
        
        loc = r.headers.get("location", "")
        m = re.search(r'[?&]state=([^&]+)', loc)
        return urllib.parse.unquote(m.group(1)) if m else challenge_state

    def step5_submit_password(self, email: str, password: str, pw_state: str) -> str:
        """设置密码"""
        self.log("Step 5: 设置密码...")
        
        # 确保包含会话cookies
        if hasattr(self.ex, 'session') and self.session_cookies:
            self.ex.session.cookies.update(self.session_cookies)
        
        r = self.ex.post(
            f"{AUTH0_BASE}/u/signup/password",
            params={"state": pw_state},
            data={"state": pw_state, "email": email, "password": password,
                  "passwordPolicy.isFlexible": "false",
                  "strengthPolicy": "good", "complexityOptions.minLength": "8"},
        )
        
        # 更新cookies
        if hasattr(r, 'cookies'):
            self.session_cookies.update(r.cookies)
        
        loc = r.headers.get("location", "")
        m = re.search(r'[?&]state=([^&]+]', loc)
        return urllib.parse.unquote(m.group(1)) if m else pw_state

    def step6_resume_and_get_key(self, resume_state: str) -> str:
        """完成授权流程并获取API密钥"""
        self.log("Step 6: 完成授权流程...")
        
        # 确保包含会话cookies
        if hasattr(self.ex, 'session') and self.session_cookies:
            self.ex.session.cookies.update(self.session_cookies)
        
        self.ex.get(f"{AUTH0_BASE}/authorize/resume", params={"state": resume_state})
        r = self.ex.get(f"{APP_BASE}/api/keys", headers={"accept": "application/json"})
        try:
            keys = r.json()
            if keys and isinstance(keys, list):
                return keys[0].get("key", "")
        except Exception:
            pass
        return ""
