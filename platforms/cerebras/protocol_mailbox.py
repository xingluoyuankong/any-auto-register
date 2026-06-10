"""Cerebras 协议邮箱注册 worker - 增强版。"""
from __future__ import annotations

from typing import Callable, Optional

# 优先使用增强版，绕过 Stytch SDK 限制
try:
    from platforms.cerebras.core_enhanced import CerebrasRegisterEnhanced
    ENHANCED_AVAILABLE = True
except ImportError:
    ENHANCED_AVAILABLE = False
    from platforms.cerebras.core import CerebrasRegister


class CerebrasProtocolMailboxWorker:
    def __init__(self, *, executor, log_fn: Callable[[str], None] = print, use_enhanced: bool = True):
        self.log = log_fn
        
        # 使用增强版（如果可用）
        if use_enhanced and ENHANCED_AVAILABLE:
            self.log("[增强] 使用 CerebrasRegisterEnhanced (绕过 Stytch SDK)")
            self.client = CerebrasRegisterEnhanced(executor=executor, log_fn=log_fn)
        else:
            self.client = CerebrasRegister(executor=executor, log_fn=log_fn)

    def run(
        self,
        *,
        email: str,
        password: str,
        otp_callback: Optional[Callable[[], str]] = None,
    ) -> dict:
        self.log(f"=" * 50)
        self.log(f"Cerebras 纯协议注册 - 邮箱: {email}")
        self.log(f"=" * 50)
        
        # Step 1: 发送 OTP
        method_id = self.client.step1_send_otp(email)

        otp = otp_callback() if otp_callback else input("OTP: ")
        if not otp:
            raise RuntimeError("未获取到验证码")
        self.log(f"验证码: {otp}")

        session = self.client.step2_verify_otp(email, otp, method_id)
        api_key = self.client.step3_get_or_create_api_key()

        self.log(f"API Key: {api_key[:20]}..." if api_key else "未获取到 API Key")
        return {
            "email": email,
            "password": "",
            "api_key": api_key,
            "user_id": session.get("user_id", ""),
            "session_token": session.get("session_token", ""),
            "session_jwt": session.get("session_jwt", ""),
        }
