"""TempMail.so 免费临时邮箱 provider.

这个 provider 保持原来的免费接口形态：不强制 API Key。
如果接口或 DNS 当前不可用，会明确失败并交给上层 fallback，绝不生成假邮箱。
"""

from __future__ import annotations

import random
import re
import string
import time
from typing import Optional

import requests

from core.base_mailbox import BaseMailbox, MailboxAccount
from providers.registry import register_provider


class TempMailSoMailbox(BaseMailbox):
    """TempMail.so 临时邮箱实现。"""

    API_BASE = "https://api.tempmail.so"
    DOMAINS = ["tempmail.so", "tmpmail.org", "tempmail.ltd", "tempmail.io"]

    def __init__(
        self,
        proxy: Optional[str] = None,
        api_key: Optional[str] = None,
        domain: Optional[str] = None,
        api_base: Optional[str] = None,
    ):
        self.api_base = (api_base or self.API_BASE).rstrip("/")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self.api_key = (api_key or "").strip()
        self._email: Optional[str] = None
        self._token: Optional[str] = None
        self._specified_domain = (domain or "").strip()
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        if self.api_key:
            self._session.headers.update({"Authorization": f"Bearer {self.api_key}"})

    @staticmethod
    def _generate_random_username(length: int = 10) -> str:
        return "".join(random.choices(string.ascii_lowercase + string.digits, k=length))

    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[dict] = None,
        json_data: Optional[dict] = None,
    ):
        url = f"{self.api_base}/{endpoint.lstrip('/')}"
        try:
            if method.upper() == "GET":
                response = self._session.get(url, params=params, timeout=15)
            elif method.upper() == "POST":
                response = self._session.post(url, json=json_data, timeout=15)
            else:
                raise ValueError(f"不支持的 HTTP 方法: {method}")
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as exc:
            raise RuntimeError(f"TempMail.so API 请求失败: {method.upper()} {url} -> {exc}") from exc
        except ValueError as exc:
            raise RuntimeError(f"TempMail.so API 返回的不是 JSON: {url}") from exc

    def _get_domains(self) -> list[str]:
        if self._specified_domain:
            return [self._specified_domain]
        result = self._make_request("GET", "/domains")
        if isinstance(result, list):
            domains = [str(item.get("domain") if isinstance(item, dict) else item).strip() for item in result]
            domains = [item for item in domains if item]
            if domains:
                return domains
        if isinstance(result, dict):
            raw_domains = result.get("domains") or result.get("data") or result.get("items")
            if isinstance(raw_domains, list):
                domains = [str(item.get("domain") if isinstance(item, dict) else item).strip() for item in raw_domains]
                domains = [item for item in domains if item]
                if domains:
                    return domains
        raise RuntimeError(f"TempMail.so 域名接口没有返回可用域名: {result}")

    def get_email(self) -> MailboxAccount:
        domains = self._get_domains()
        domain = random.choice(domains)
        username = self._generate_random_username()
        self._email = f"{username}@{domain}"

        result = self._make_request("POST", "/inboxes", json_data={"address": self._email})
        if not isinstance(result, dict):
            raise RuntimeError(f"TempMail.so 创建邮箱返回非法数据: {result}")

        self._token = str(result.get("token") or result.get("id") or "").strip()
        returned_email = str(result.get("email") or result.get("address") or "").strip()
        if returned_email:
            self._email = returned_email
        if not self._token:
            raise RuntimeError(f"TempMail.so 创建邮箱未返回 token/id: {result}")

        print(f"[邮箱-TempMail.so] 创建临时邮箱成功: {self._email}")
        return MailboxAccount(
            email=self._email,
            account_id=self._token,
            extra={
                "mailbox_provider_key": "tempmail_so_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "tempmail_so",
                    "resource_type": "mailbox",
                    "resource_identifier": self._token,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "token": self._token,
                        "domain": domain,
                        "api_base": self.api_base,
                    },
                },
            },
        )

    def _list_messages(self, account: MailboxAccount) -> list[dict]:
        token = account.account_id or self._token
        result = self._make_request("GET", f"/inboxes/{token}/messages")
        if isinstance(result, list):
            return [item for item in result if isinstance(item, dict)]
        if isinstance(result, dict):
            for key in ("messages", "mails", "items", "data"):
                value = result.get(key)
                if isinstance(value, list):
                    return [item for item in value if isinstance(item, dict)]
        return []

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            return {
                str(message.get("id") or message.get("message_id") or "")
                for message in self._list_messages(account)
                if message.get("id") or message.get("message_id")
            }
        except Exception as exc:
            print(f"[邮箱-TempMail.so] 获取历史邮件快照失败: {exc}")
            return set()

    def wait_for_code(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None,
        code_pattern: Optional[str] = None,
        log_fn=None,
    ) -> str:
        seen = set(before_ids or set())
        start = time.time()
        pattern = re.compile(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)")

        def log(message: str) -> None:
            if log_fn:
                log_fn(message)
            else:
                print(message)

        log(f"[邮箱-TempMail.so] 开始等待验证码: 超时={timeout}秒 历史邮件={len(seen)} 关键词={keyword or '空'}")
        while time.time() - start < timeout:
            try:
                for message in self._list_messages(account):
                    mid = str(message.get("id") or message.get("message_id") or "")
                    if not mid or mid in seen:
                        continue
                    subject = str(message.get("subject") or "")
                    text = " ".join(
                        str(message.get(key) or "")
                        for key in ("subject", "body", "text", "html", "content", "preview", "snippet")
                    )
                    if keyword and str(keyword).lower() not in text.lower():
                        log(f"[邮箱-TempMail.so] 新邮件关键词不匹配，跳过: id={mid[:12]} subject={subject[:80]}")
                        continue
                    match = pattern.search(text)
                    if match:
                        seen.add(mid)
                        code = match.group(1) if match.groups() else match.group(0)
                        log(f"[邮箱-TempMail.so] 成功提取验证码: {code}")
                        return code
                    log(f"[邮箱-TempMail.so] 新邮件未匹配验证码: id={mid[:12]} subject={subject[:80]}")
            except Exception as exc:
                log(f"[邮箱-TempMail.so] 获取邮件失败: {exc}")
            time.sleep(3)
        raise TimeoutError(f"TempMail.so 等待验证码超时 ({timeout}s)")

    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None,
    ) -> str:
        from core.base_mailbox import _extract_verification_link

        seen = set(before_ids or set())
        start = time.time()
        while time.time() - start < timeout:
            try:
                for message in self._list_messages(account):
                    mid = str(message.get("id") or message.get("message_id") or "")
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    text = " ".join(str(message.get(key) or "") for key in ("subject", "body", "text", "html", "content"))
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[邮箱-TempMail.so] 找到验证链接: {link}")
                        return link
            except Exception as exc:
                print(f"[邮箱-TempMail.so] 获取邮件失败: {exc}")
            time.sleep(3)
        raise TimeoutError(f"TempMail.so 等待验证链接超时 ({timeout}s)")


register_provider("mailbox", "tempmail_so_api")(TempMailSoMailbox)
