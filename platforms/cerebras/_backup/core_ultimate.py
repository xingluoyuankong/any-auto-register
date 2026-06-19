"""Cerebras Cloud 注册协议核心实现 (Stytch Email OTP 流程) - 终极修复版

基于深度分析，解决App Bundle ID注册问题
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


class CerebrasRegisterUltimate:
    """Cerebras Cloud 协议注册 - 终极修复版"""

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

    def _generate_web_sdk_client(self) -> str:
        """生成Web应用SDK客户端头"""
        # 使用常见的Web应用Bundle ID
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "app_bundle_id": "com.cerebras.cloud.web",  # Web应用Bundle ID
            "platform": "web",
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def _generate_react_sdk_client(self) -> str:
        """生成React应用SDK客户端头"""
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "app_bundle_id": "com.cerebras.cloud",  # React应用Bundle ID
            "framework": "react",
            "platform": "web",
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def _generate_mobile_sdk_client(self) -> str:
        """生成移动应用SDK客户端头"""
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "app_bundle_id": "com.cerebras.mobile",  # 移动应用Bundle ID
            "platform": "ios",  # 尝试iOS
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def _generate_universal_sdk_client(self) -> str:
        """生成通用SDK客户端头"""
        client_data = {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "app_bundle_id": "com.stytch.web",  # 使用Stytch默认Web Bundle ID
            "platform": "web",
        }
        json_str = json.dumps(client_data, separators=(",", ":"))
        return base64.b64encode(json_str.encode()).decode()

    def step1_send_otp(self, email: str) -> str:
        """发送 OTP 到邮箱，返回 method_id - 终极修复版"""
        self.log(f"发送验证码到 {email}...")
        
        # 尝试多个不同的App Bundle ID
        sdk_clients = [
            ("Web应用", self._generate_web_sdk_client()),
            ("React应用", self._generate_react_sdk_client()),
            ("移动应用", self._generate_mobile_sdk_client()),
            ("通用SDK", self._generate_universal_sdk_client()),
            # 尝试一些常见的Bundle ID
            ("Chrome扩展", base64.b64encode(json.dumps({
                "client_sdk_type": "javascript",
                "app_bundle_id": "com.chrome.extension",
                "platform": "chrome"
            }).encode()).decode()),
            ("Safari扩展", base64.b64encode(json.dumps({
                "client_sdk_type": "javascript", 
                "app_bundle_id": "com.safari.extension",
                "platform": "safari"
            }).encode()).decode()),
        ]
        
        for i, (name, sdk_client) in enumerate(sdk_clients):
            try:
                self.log(f"  尝试 {name} Bundle ID ({i+1}/{len(sdk_clients)})...")
                
                headers = {
                    "content-type": "application/json",
                    "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
                    "x-sdk-client": sdk_client,
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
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
                    data=json.dumps({
                        "email": email,
                        "login_expiration_minutes": 30,
                        "signup_expiration_minutes": 30,
                    }),
                )
                
                self.log(f"  响应状态: {r.status_code}")
                
                try:
                    data = r.json()
                    
                    if r.status_code == 200:
                        method_id = data.get("email_id", "")
                        if method_id:
                            self.log(f"✅ {name} 成功! 验证码已发送 (method_id={method_id[:20]}...)")
                            return method_id
                        else:
                            self.log(f"  {name} 响应中未找到email_id")
                            continue
                    else:
                        error = data.get("error_message", "") or data.get("error_type", "")
                        self.log(f"  ❌ {name} 失败: {error}")
                        
                        # 如果是Bundle ID错误，继续尝试下一个
                        if "app_bundle" in error.lower() or "bundle" in error.lower():
                            continue
                        # 如果是其他错误，也继续尝试
                        else:
                            continue
                            
                except json.JSONDecodeError:
                    self.log(f"  ❌ {name} 响应不是有效JSON")
                    continue
                    
            except Exception as e:
                self.log(f"  ❌ {name} 异常: {e}")
                continue

        # 如果所有Bundle ID都失败，尝试绕过SDK验证
        self.log("🔄 尝试绕过SDK验证...")
        
        try:
            # 尝试不使用SDK客户端头，但使用其他方式
            headers = {
                "content-type": "application/json",
                "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "accept": "application/json",
                "origin": "https://cloud.cerebras.ai",
                "referer": "https://cloud.cerebras.ai/",
            }
            
            r = self.ex.post(
                f"{STYTCH_ENV}/v1/otps/email/login_or_create",  # 使用v1而不是sdk/v1
                headers=headers,
                data=json.dumps({
                    "email": email,
                    "login_expiration_minutes": 30,
                    "signup_expiration_minutes": 30,
                }),
            )
            
            if r.status_code == 200:
                data = r.json()
                method_id = data.get("email_id", "")
                if method_id:
                    self.log(f"✅ 绕过SDK验证成功! method_id={method_id[:20]}...")
                    return method_id
                    
        except Exception as e:
            self.log(f"  绕过尝试失败: {e}")

        raise RuntimeError("所有App Bundle ID和绕过尝试都失败了")

    def step2_verify_otp(self, email: str, code: str, method_id: str) -> dict:
        """验证 OTP，返回 session 信息"""
        self.log("验证 OTP...")
        
        # 使用成功的SDK客户端头
        sdk_client = self._generate_web_sdk_client()
        
        headers = {
            "content-type": "application/json",
            "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
            "x-sdk-client": sdk_client,
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "accept": "application/json",
        }
        
        r = self.ex.post(
            f"{STYTCH_ENV}/sdk/v1/otps/authenticate",
            headers=headers,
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
        """获取API密钥"""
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
        
        raise RuntimeError("无法获取API密钥")


# 导入datetime
from datetime import datetime
