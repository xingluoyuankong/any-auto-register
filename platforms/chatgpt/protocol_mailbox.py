"""ChatGPT 协议邮箱注册 worker。"""
from __future__ import annotations

import re
from typing import Any, Callable

from platforms.chatgpt.register import RegistrationEngine


class _MailboxEmailService:
    def __init__(self, *, mailbox, mailbox_account, provider: str, before_ids: set | None = None):
        self.service_type = type("ST", (), {"value": provider})()
        self._mailbox = mailbox
        self._mailbox_account = mailbox_account
        self._before_ids = set(before_ids or set())
        self._acct = None

    def create_email(self, config=None):
        self._acct = self._mailbox_account
        return {
            "email": self._mailbox_account.email,
            "service_id": getattr(self._mailbox_account, "account_id", ""),
            "token": getattr(self._mailbox_account, "account_id", ""),
        }

    def get_verification_code(self, email=None, email_id=None, timeout=120, pattern=None, otp_sent_at=None):
        acct = self._acct or self._mailbox_account
        patterns: list[str | None] = []
        if pattern:
            patterns.append(pattern)
        patterns.extend([
            r"(?:verification\s*code|login\s*code|code|otp|验证码)[^0-9]{0,20}(\d{6})",
            r"(?<!\d)(\d{6})(?!\d)",
            r"(?<!\d)(\d{4,8})(?!\d)",
            None,
        ])

        seen_patterns: set[str] = set()
        unique_patterns: list[str | None] = []
        for item in patterns:
            key = item if item is not None else "__NONE__"
            if key in seen_patterns:
                continue
            seen_patterns.add(key)
            unique_patterns.append(item)

        for code_pattern in unique_patterns:
            try:
                code = self._mailbox.wait_for_code(
                    acct,
                    keyword="",
                    timeout=timeout,
                    before_ids=self._before_ids,
                    code_pattern=code_pattern,
                )
                if code:
                    text = str(code).strip()
                    match = re.search(r"(?<!\d)(\d{4,8})(?!\d)", text)
                    return match.group(1) if match else text
            except TimeoutError:
                continue
            except Exception:
                continue

        return None

    def update_status(self, success, error=None):
        return None

    @property
    def status(self):
        return None


class ChatGPTProtocolMailboxWorker:
    def __init__(
        self,
        *,
        mailbox,
        mailbox_account,
        provider: str,
        proxy_url: str | None = None,
        log_fn: Callable[[str], None] = print,
        protocol_mode: str = "1",
        extra: dict[str, Any] | None = None,
        before_ids: set | None = None,
    ):
        if not mailbox or not mailbox_account:
            raise ValueError("ChatGPT 注册流程依赖 mailbox provider，当前未获取到邮箱账号")
        self._mailbox = mailbox
        self._mailbox_account = mailbox_account
        self._proxy_url = proxy_url
        self._log_fn = log_fn
        self._protocol_mode = str(protocol_mode or "1").strip().lower()
        self._provider = str(provider or "").strip()
        self._extra = dict(extra or {})
        self._before_ids = set(before_ids or set()) if before_ids is not None else None
        email_service = _MailboxEmailService(
            mailbox=mailbox,
            mailbox_account=mailbox_account,
            provider=provider,
            before_ids=before_ids,
        )
        self.engine = RegistrationEngine(
            email_service=email_service,
            proxy_url=proxy_url,
            callback_logger=log_fn,
        )

    def run(
        self,
        *,
        email: str,
        password: str,
        otp_callback: Callable[[], str] | None = None,
        **kwargs: Any,
    ) -> Any:
        """与 ``ProtocolMailboxAdapter.register_runner`` 对齐：会传入 ``otp_callback``（本 worker 经 mailbox 收信，此处忽略）。"""
        _ = otp_callback
        _ = kwargs
        if self._protocol_mode in ("2", "v2", "codex_cli", "gpt_reg"):
            from platforms.chatgpt.codex_cli_protocol_v2 import run_codex_cli_protocol_v2
            from platforms.chatgpt.constants import OTP_CODE_SIMPLE_PATTERN

            result = run_codex_cli_protocol_v2(
                email=email,
                password=password or None,
                mailbox=self._mailbox,
                mailbox_account=self._mailbox_account,
                provider=self._provider,
                proxy_url=self._proxy_url,
                log_fn=self._log_fn,
                otp_code_pattern=str(self._extra.get("chatgpt_otp_code_pattern") or OTP_CODE_SIMPLE_PATTERN),
                extra=self._extra,
                before_ids=self._before_ids,
            )
        else:
            self.engine.email = email
            self.engine.password = password
            result = self.engine.run()
        if not result or not result.success:
            raise RuntimeError(result.error_message if result else "注册失败")
        return result
