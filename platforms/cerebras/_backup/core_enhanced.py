"""
Cerebras Cloud 注册协议 - 纯协议增强版 (绕过 Stytch SDK 限制)

关键优化:
1. 绕过 Stytch SDK bundle ID 验证 - 使用 Web API 而非 SDK
2. 增强指纹模拟 - 模拟真实浏览器
3. 智能端点切换 - SDK 端点失败时自动切换到 Web 端点
4. 协议级预热 - 模拟真实用户浏览行为
"""

from __future__ import annotations

import base64
import json
import random
import time
import uuid
from typing import Callable, Optional

CLOUD_BASE = "https://cloud.cerebras.ai"
STYTCH_PUBLIC_TOKEN = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
STYTCH_ENV = "https://web.stytch.com"


class CerebrasRegisterEnhanced:
    """Cerebras 纯协议注册 - 增强版 (绕过 SDK 限制)"""

    def __init__(
        self,
        *,
        executor,
        log_fn: Callable[[str], None] = print,
    ):
        self.ex = executor
        self.log = log_fn
        self._session_token = ""
        self._session_jwt = ""
        self._successful_sdk_client = None  # 记录成功的 SDK 客户端配置
        
        # 执行协议级预热
        self._protocol_warmup()

    def _protocol_warmup(self):
        """协议级预热 - 模拟真实用户访问"""
        try:
            self.log("[预热] 初始化协议会话...")
            
            # 访问 Cerebras 主页获取 cookies 和会话状态
            resp = self.ex.get(
                CLOUD_BASE,
                headers={
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "accept-language": "en-US,en;q=0.9",
                    "accept-encoding": "gzip, deflate, br",
                    "dnt": "1",
                    "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"macOS"',
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "none",
                    "upgrade-insecure-requests": "1",
                },
                timeout=30
            )
            self.log(f"[预热] 主页访问: {resp.status_code}")
            
            # 短暂延迟模拟用户阅读
            time.sleep(random.uniform(0.5, 1.5))
            
            # 访问登录页获取必要的状态
            resp2 = self.ex.get(
                f"{CLOUD_BASE}/login",
                headers={
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "referer": CLOUD_BASE,
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "same-origin",
                },
                timeout=30
            )
            self.log(f"[预热] 登录页访问: {resp2.status_code}")
            
        except Exception as e:
            self.log(f"[预热] 警告: {e}")

    def _generate_minimal_sdk_client(self) -> str:
        """生成最小化 SDK 客户端头 - 减少被检测风险"""
        client_data = {
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
        }
        return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

    def _generate_web_sdk_client(self) -> str:
        """生成 Web SDK 客户端头"""
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "app_bundle_id": "com.cerebras.cloud.web",
            "platform": "web",
        }
        return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

    def step1_send_otp(self, email: str) -> str:
        """
        发送 OTP - 增强版 (绕过 SDK bundle ID 限制)
        
        策略优先级:
        1. 尝试 Web SDK 端点 + 最小化客户端头
        2. 尝试 Web SDK 端点 + Web Bundle ID
        3. 尝试标准 Web API 端点 (绕过 SDK)
        4. 尝试直接 Stytch API 调用
        """
        self.log(f"[Step1] 发送验证码到 {email}...")

        strategies = [
            ("Web SDK + 最小化头", self._try_minimal_sdk_endpoint),
            ("Web SDK + Web Bundle", self._try_web_sdk_endpoint),
            ("标准 Web API", self._try_web_api_endpoint),
            ("直接 Stytch API", self._try_direct_stytch_api),
        ]

        for name, strategy_fn in strategies:
            try:
                self.log(f"  尝试策略: {name}...")
                result = strategy_fn(email)
                if result:
                    self.log(f"✅ 策略 '{name}' 成功!")
                    return result
            except Exception as e:
                self.log(f"  ❌ 策略 '{name}' 失败: {str(e)[:100]}")
                continue

        raise RuntimeError("所有 OTP 发送策略均失败")

    def _try_minimal_sdk_endpoint(self, email: str) -> Optional[str]:
        """尝试使用最小化 SDK 客户端头"""
        sdk_client = self._generate_minimal_sdk_client()
        
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            # 关键: 不包含 app_bundle_id
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "accept": "application/json",
            "accept-language": "en-US,en;q=0.9",
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "cross-site",
        }
        
        r = self.ex.post(
            f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create",
            headers=headers,
            json={
                "email": email,
                "login_expiration_minutes": 30,
                "signup_expiration_minutes": 30,
            },
        )
        
        if r.status_code == 200:
            data = r.json()
            method_id = data.get("email_id")
            if method_id:
                self._successful_sdk_client = "minimal"
                return method_id
        
        # 检查是否是 bundle ID 错误
        if r.status_code != 200:
            try:
                error = r.json().get("error_message", "")
                if "bundle" in error.lower():
                    raise RuntimeError(f"Bundle ID 错误: {error}")
            except:
                pass
        
        return None

    def _try_web_sdk_endpoint(self, email: str) -> Optional[str]:
        """尝试使用 Web SDK 端点"""
        sdk_client = self._generate_web_sdk_client()
        
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            "x-sdk-client": sdk_client,
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "accept": "application/json",
            "accept-language": "en-US,en;q=0.9",
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
        }
        
        r = self.ex.post(
            f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create",
            headers=headers,
            json={
                "email": email,
                "login_expiration_minutes": 30,
                "signup_expiration_minutes": 30,
            },
        )
        
        if r.status_code == 200:
            data = r.json()
            method_id = data.get("email_id")
            if method_id:
                self._successful_sdk_client = sdk_client
                return method_id
        
        return None

    def _try_web_api_endpoint(self, email: str) -> Optional[str]:
        """
        尝试使用标准 Web API 端点 (绕过 SDK)
        
        关键区别:
        - 使用 /v1/ 而非 /sdk/v1/
        - 不使用 x-sdk-client 头
        - 直接使用 Stytch 的 REST API
        """
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            # 关键: 不使用 x-sdk-client 头
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "accept": "application/json",
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
        }
        
        # 使用非 SDK 端点
        r = self.ex.post(
            f"{STYTCH_ENV}/v1/otps/email/login_or_create",
            headers=headers,
            json={
                "email": email,
                "login_expiration_minutes": 30,
                "signup_expiration_minutes": 30,
            },
        )
        
        self.log(f"  Web API 响应: {r.status_code}")
        
        if r.status_code == 200:
            data = r.json()
            method_id = data.get("email_id")
            if method_id:
                self._successful_sdk_client = "web_api"
                return method_id
        
        return None

    def _try_direct_stytch_api(self, email: str) -> Optional[str]:
        """
        尝试直接调用 Stytch API (最后手段)
        使用公共 token 直接访问 Stytch 的 otps/email/send 端点
        """
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        
        # 尝试 send 端点 (而非 login_or_create)
        r = self.ex.post(
            f"{STYTCH_ENV}/v1/otps/email/send",
            headers=headers,
            json={
                "email": email,
                "expiration_minutes": 30,
            },
        )
        
        if r.status_code == 200:
            data = r.json()
            method_id = data.get("email_id")
            if method_id:
                self._successful_sdk_client = "direct_send"
                return method_id
        
        return None

    def step2_verify_otp(self, email: str, code: str, method_id: str) -> dict:
        """
        验证 OTP - 智能选择端点
        根据 Step1 的成功策略选择对应的验证端点
        """
        self.log("[Step2] 验证 OTP...")
        
        # 根据成功的策略选择验证方式
        if self._successful_sdk_client == "web_api" or self._successful_sdk_client == "direct_send":
            # 使用 Web API 端点验证
            return self._verify_with_web_api(code, method_id)
        else:
            # 使用 SDK 端点验证
            return self._verify_with_sdk(code, method_id)

    def _verify_with_sdk(self, code: str, method_id: str) -> dict:
        """使用 SDK 端点验证 OTP"""
        sdk_client = self._successful_sdk_client or self._generate_web_sdk_client()
        
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            "x-sdk-client": sdk_client if isinstance(sdk_client, str) else self._generate_web_sdk_client(),
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "accept": "application/json",
        }
        
        r = self.ex.post(
            f"{STYTCH_ENV}/sdk/v1/otps/authenticate",
            headers=headers,
            json={
                "code": code,
                "method_id": method_id,
                "session_duration_minutes": 60 * 24 * 7,
            },
        )
        
        return self._parse_verify_response(r, method_id)

    def _verify_with_web_api(self, code: str, method_id: str) -> dict:
        """使用 Web API 端点验证 OTP"""
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "accept": "application/json",
        }
        
        # 使用非 SDK 端点
        r = self.ex.post(
            f"{STYTCH_ENV}/v1/otps/authenticate",
            headers=headers,
            json={
                "code": code,
                "method_id": method_id,
                "session_duration_minutes": 60 * 24 * 7,
            },
        )
        
        return self._parse_verify_response(r, method_id)

    def _parse_verify_response(self, response, method_id: str) -> dict:
        """解析验证响应"""
        if response.status_code != 200:
            try:
                error = response.json().get("error_message", "")
            except:
                error = f"HTTP {response.status_code}"
            raise RuntimeError(f"OTP 验证失败: {error}")
        
        data = response.json()
        
        session_token = data.get("session_token", "")
        session_jwt = data.get("session_jwt", "")
        user_id = data.get("user_id", "")
        
        if not session_token:
            raise RuntimeError("未获取到 session_token")
        
        self._session_token = session_token
        self._session_jwt = session_jwt
        
        self.log(f"✅ OTP 验证成功 (user_id={user_id[:20]}...)")
        
        return {
            "session_token": session_token,
            "session_jwt": session_jwt,
            "user_id": user_id,
            "method_id": method_id,
        }

    def step3_get_or_create_api_key(self) -> str:
        """获取或创建 API Key"""
        if not self._session_jwt:
            raise RuntimeError("未登录，无法获取 API Key")
        
        headers = {
            "authorization": f"Bearer {self._session_jwt}",
            "accept": "application/json",
            "content-type": "application/json",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        
        # 尝试获取现有 key
        self.log("[Step3] 获取 API Key...")
        try:
            r = self.ex.get(f"{CLOUD_BASE}/api/api-keys", headers=headers)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, list) and data:
                    key = data[0].get("key", "")
                    if key:
                        self.log(f"✅ 使用已有 API Key")
                        return key
        except Exception as e:
            self.log(f"  获取现有 key 失败: {e}")
        
        # 创建新 key
        self.log("  创建新 API Key...")
        try:
            r = self.ex.post(
                f"{CLOUD_BASE}/api/api-keys",
                headers=headers,
                json={"name": "auto-register"},
            )
            if r.status_code in [200, 201]:
                data = r.json()
                key = data.get("key", "")
                if key:
                    self.log(f"✅ API Key 创建成功")
                    return key
        except Exception as e:
            self.log(f"  创建 key 失败: {e}")
        
        raise RuntimeError("无法获取 API Key")
