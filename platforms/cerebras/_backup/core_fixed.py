"""Cerebras Cloud 注册协议核心实现 (Stytch Email OTP 流程) - 修复版

流程:
  1. POST Stytch OTP send → 发送验证码到邮箱
  2. POST Stytch OTP authenticate → 验证 OTP，获取 session
  3. GET /api/api-keys → 获取已有 API Key
  4. POST /api/api-keys → 创建新 API Key（如果没有）
"""
from __future__ import annotations

import base64
import json
import re
import uuid
from typing import Callable, Optional

CLOUD_BASE = "https://cloud.cerebras.ai"

# Stytch public token (embedded in the Cerebras frontend JS)
STYTCH_PUBLIC_TOKEN = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
STYTCH_ENV = "https://web.stytch.com"


class CerebrasRegisterFixed:
    """Cerebras Cloud 协议注册 - 修复版"""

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

    def _generate_sdk_client(self) -> str:
        """生成有效的 x-sdk-client header - 修复版"""
        # 基于真实浏览器行为生成客户端头
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "client_type": "browser",  # 添加客户端类型
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",  # 添加用户代理
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def _generate_desktop_sdk_client(self) -> str:
        """生成桌面版SDK客户端头"""
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "client_type": "desktop",
            "platform": "web",
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def step1_send_otp(self, email: str) -> str:
        """发送 OTP 到邮箱，返回 method_id - 修复版"""
        self.log(f"发送验证码到 {email}...")
        
        # 尝试多个不同的客户端头
        sdk_clients = [
            self._generate_sdk_client(),
            self._generate_desktop_sdk_client(),
            # 简化版本
            base64.b64encode(json.dumps({
                "client_sdk_type": "javascript",
                "client_sdk_version": "6.0.9"
            }).encode()).decode()
        ]
        
        for i, sdk_client in enumerate(sdk_clients):
            try:
                self.log(f"  尝试客户端头版本 {i+1}/3...")
                
                r = self.ex.post(
                    f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create",
                    headers={
                        "content-type": "application/json",
                        "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
                        "x-sdk-client": sdk_client,
                        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                        "accept": "application/json",
                        "accept-language": "en-US,en;q=0.9",
                    },
                    data=json.dumps({
                        "email": email,
                        "login_expiration_minutes": 30,
                        "signup_expiration_minutes": 30,
                    }),
                )
                
                self.log(f"  响应状态: {r.status_code}")
                
                try:
                    data = r.json()
                    self.log(f"  响应数据: {data}")
                except Exception:
                    data = {}
                
                if r.status_code == 200:
                    method_id = data.get("email_id", "")
                    if method_id:
                        self.log(f"✅ 验证码已发送 (method_id={method_id[:20]}...)")
                        return method_id
                    else:
                        self.log("  响应中未找到email_id")
                        continue
                        
                else:
                    error = data.get("error_message", "") or data.get("error_type", "") or str(r.status_code)
                    self.log(f"  ❌ 客户端头版本 {i+1} 失败: {error}")
                    if i < len(sdk_clients) - 1:
                        continue
                    else:
                        raise RuntimeError(f"Stytch OTP 发送失败: {error}")
                        
            except Exception as e:
                self.log(f"  ❌ 客户端头版本 {i+1} 异常: {e}")
                if i < len(sdk_clients) - 1:
                    continue
                else:
                    raise RuntimeError(f"Stytch OTP 发送异常: {e}")

    def step2_verify_otp(self, email: str, code: str, method_id: str) -> dict:
        """验证 OTP，返回 session 信息 - 修复版"""
        self.log("验证 OTP...")
        
        # 使用成功的客户端头
        sdk_client = self._generate_sdk_client()
        
        r = self.ex.post(
            f"{STYTCH_ENV}/sdk/v1/otps/authenticate",
            headers={
                "content-type": "application/json",
                "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
                "x-sdk-client": sdk_client,
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "accept": "application/json",
            },
            data=json.dumps({
                "code": code,
                "method_id": method_id,
                "session_duration_minutes": 60 * 24 * 7,
            }),
        )
        
        try:
            data = r.json()
            self.log(f"OTP验证响应: {data}")
        except Exception:
            raise RuntimeError(f"OTP 验证失败: HTTP {r.status_code}")

        if r.status_code != 200:
            error = data.get("error_message", "") or data.get("error_type", "")
            raise RuntimeError(f"OTP 验证失败: {error}")

        # 提取session信息
        session_token = data.get("session_token", "")
        session_jwt = data.get("session_jwt", "")
        
        if not session_token:
            raise RuntimeError("未获取到session_token")
        
        self._session_token = session_token
        self._session_jwt = session_jwt
        
        self.log(f"✅ OTP验证成功，session已建立")
        
        return {
            "session_token": session_token,
            "session_jwt": session_jwt,
            "user_id": data.get("user_id", ""),
            "email": data.get("email", email),
        }

    def step3_get_api_keys(self, session_info: dict) -> str:
        """获取API密钥 - 修复版"""
        self.log("获取API密钥...")
        
        # 使用session token访问Cerebras API
        headers = {
            "authorization": f"Bearer {session_info['session_jwt']}",
            "content-type": "application/json",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        
        # 尝试获取现有API密钥
        try:
            r = self.ex.get(f"{CLOUD_BASE}/api/api-keys", headers=headers)
            
            if r.status_code == 200:
                try:
                    data = r.json()
                    self.log(f"API密钥列表响应: {data}")
                    
                    if isinstance(data, list) and len(data) > 0:
                        # 返回第一个可用的API密钥
                        api_key = data[0].get("key", "")
                        if api_key:
                            self.log(f"✅ 找到现有API密钥: {api_key}")
                            return api_key
                except Exception:
                    pass
                    
        except Exception as e:
            self.log(f"获取现有API密钥失败: {e}")
        
        # 如果没有现有密钥，尝试创建新的
        self.log("尝试创建新的API密钥...")
        
        try:
            create_data = {
                "name": f"API Key - {datetime.now().strftime('%Y%m%d_%H%M%S')}",
                "description": "Created via auto-register",
            }
            
            r = self.ex.post(
                f"{CLOUD_BASE}/api/api-keys",
                headers=headers,
                data=json.dumps(create_data)
            )
            
            if r.status_code == 200 or r.status_code == 201:
                try:
                    data = r.json()
                    self.log(f"创建API密钥响应: {data}")
                    
                    api_key = data.get("key", "")
                    if api_key:
                        self.log(f"✅ 创建新API密钥成功: {api_key}")
                        return api_key
                except Exception:
                    pass
                    
        except Exception as e:
            self.log(f"创建新API密钥失败: {e}")
        
        # 最后尝试其他可能的端点
        alternative_endpoints = [
            f"{CLOUD_BASE}/api/keys",
            f"{CLOUD_BASE}/v1/api-keys",
            f"{CLOUD_BASE}/api/user/api-keys",
        ]
        
        for endpoint in alternative_endpoints:
            try:
                self.log(f"尝试端点: {endpoint}")
                r = self.ex.get(endpoint, headers=headers)
                
                if r.status_code == 200:
                    try:
                        data = r.json()
                        if isinstance(data, list) and len(data) > 0:
                            api_key = data[0].get("key", "") or data[0].get("api_key", "")
                            if api_key:
                                self.log(f"✅ 从备用端点获取API密钥: {api_key}")
                                return api_key
                    except Exception:
                        pass
                        
            except Exception as e:
                continue
        
        raise RuntimeError("无法获取API密钥")


def test_cerebras_fixed():
    """测试修复版Cerebras注册"""
    print("🚀 测试修复版Cerebras注册流程")
    print("=" * 60)
    
    try:
        from core.executors.protocol import ProtocolExecutor
        from core.base_mailbox import create_mailbox
        
        # 初始化组件
        executor = ProtocolExecutor()
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        print(f"📧 邮箱: {email}")
        
        # 初始化修复版注册器
        cerebras = CerebrasRegisterFixed(executor=executor, log_fn=print)
        
        # 发送OTP
        method_id = cerebras.step1_send_otp(email)
        
        # 这里需要手动提供OTP或等待邮件
        print("⏳ 请检查邮箱获取OTP验证码...")
        
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        print(traceback.format_exc())
        return False


if __name__ == "__main__":
    test_cerebras_fixed()
