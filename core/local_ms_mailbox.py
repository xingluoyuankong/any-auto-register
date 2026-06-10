"""Local Microsoft mailbox pool provider.

The importer accepts Xinlan/BH Mailer "common" account rows.  Microsoft
accounts with Client Id + refresh token are read through Microsoft Graph;
rows without OAuth material fall back to IMAP only when inbound server fields
are present and usable.
"""

from __future__ import annotations

import csv
import email as email_lib
import hashlib
import imaplib
import json
import re
import ssl
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.header import decode_header
from pathlib import Path
from urllib.parse import urlparse

import requests

from core.base_mailbox import BaseMailbox, MailboxAccount, _extract_verification_link


GRAPH_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
GRAPH_MESSAGES_URL = "https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages"
DEFAULT_GRAPH_SCOPE = "https://graph.microsoft.com/Mail.Read offline_access"
DEFAULT_STATE_FILE = Path(__file__).resolve().parent.parent / "data" / ".local_ms_mailbox_pool_state.json"


@dataclass(frozen=True)
class LocalMicrosoftMailboxEntry:
    email: str
    password: str = ""
    login_account: str = ""
    imap_host: str = ""
    imap_port: str = ""
    imap_account_type: str = ""
    imap_security: str = ""
    smtp_host: str = ""
    smtp_port: str = ""
    smtp_security: str = ""
    note: str = ""
    proxy_mode: str = ""
    proxy: str = ""
    label: str = ""
    recovery_email: str = ""
    recovery_password: str = ""
    client_id: str = ""
    refresh_token: str = ""
    totp_secret: str = ""
    raw: str = ""

    @property
    def key(self) -> str:
        return self.email.strip().lower()

    @property
    def graph_ready(self) -> bool:
        return bool(self.client_id and self.refresh_token)

    @property
    def imap_ready(self) -> bool:
        return bool(self.imap_host and (self.login_account or self.email) and self.password)

    def credentials(self) -> dict:
        return {
            "email": self.email,
            "password": self.password,
            "login_account": self.login_account,
            "imap_host": self.imap_host,
            "imap_port": self.imap_port,
            "imap_account_type": self.imap_account_type,
            "imap_security": self.imap_security,
            "client_id": self.client_id,
            "refresh_token": self.refresh_token,
            "recovery_email": self.recovery_email,
            "recovery_password": self.recovery_password,
            "totp_secret": self.totp_secret,
        }


def _truthy(value: object) -> bool:
    return str(value or "").strip().lower() in {"1", "true", "yes", "on", "y"}


def _safe_text(value: object) -> str:
    return str(value or "").strip().strip("\ufeff")


def _normalize_host(value: object, *, field_name: str, allow_userinfo: bool = False) -> str:
    raw = _safe_text(value)
    if not raw:
        raise RuntimeError(f"{field_name} \u4e3a\u7a7a")
    if "@" in raw and not allow_userinfo and "://" not in raw:
        raise RuntimeError(f"{field_name} \u975e\u6cd5\uff0c\u7591\u4f3c\u628a\u90ae\u7bb1\u5730\u5740\u5f53\u6210\u4e3b\u673a\u540d: {raw}")

    parsed = urlparse(raw if "://" in raw else f"//{raw}")
    host = (parsed.hostname or "").strip().strip(".")
    if not host:
        raise RuntimeError(f"{field_name} \u65e0\u6cd5\u89e3\u6790 host: {raw}")

    for label in host.split("."):
        if len(label.encode("idna")) > 63:
            preview = label[:40] + ("..." if len(label) > 40 else "")
            raise RuntimeError(f"{field_name} \u975e\u6cd5\uff0cDNS label \u8fc7\u957f: {preview}")
    return host


def _sanitize_proxy_url(proxy_url: object) -> str:
    raw = _safe_text(proxy_url)
    if not raw:
        return ""
    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https", "socks5", "socks5h"}:
        raise RuntimeError(f"\u4ee3\u7406\u534f\u8bae\u4e0d\u53d7\u652f\u6301: {raw}")
    host = _normalize_host(raw, field_name="\u4ee3\u7406\u5730\u5740", allow_userinfo=True)
    if not parsed.port:
        raise RuntimeError(f"\u4ee3\u7406\u5730\u5740\u7f3a\u5c11\u7aef\u53e3: {raw}")
    auth = ""
    if parsed.username:
        auth = parsed.username
        if parsed.password:
            auth += f":{parsed.password}"
        auth += "@"
    return f"{parsed.scheme}://{auth}{host}:{parsed.port}"


def _default_imap_config_for_email(email: object) -> tuple[str, str, str]:
    raw = _safe_text(email).lower()
    domain = raw.split("@", 1)[1] if "@" in raw else ""
    if domain in {"outlook.com", "hotmail.com", "live.com", "msn.com"}:
        return "imap-mail.outlook.com", "993", "ssl"
    if domain == "gmail.com":
        return "imap.gmail.com", "993", "ssl"
    if domain == "qq.com":
        return "imap.qq.com", "993", "ssl"
    if domain == "163.com":
        return "imap.163.com", "993", "ssl"
    if domain == "126.com":
        return "imap.126.com", "993", "ssl"
    if domain:
        return f"imap.{domain}", "993", "ssl"
    return "", "", ""


def _csv_split(line: str, delimiter: str) -> list[str]:
    try:
        return next(csv.reader([line], delimiter=delimiter, quotechar='"', skipinitialspace=True))
    except Exception:
        return line.split(delimiter)


def split_xinlan_common_line(line: str) -> list[str]:
    text = str(line or "").strip().strip("\ufeff")
    if not text:
        return []
    if "----" in text:
        return [item.strip() for item in text.split("----")]
    if "\t" in text:
        return [item.strip() for item in text.split("\t")]
    if "，" in text:
        return [item.strip() for item in _csv_split(text, "，")]
    if "," in text:
        return [item.strip() for item in _csv_split(text, ",")]
    return [item.strip() for item in re.split(r"\s+", text) if item.strip()]


def parse_xinlan_common_rows(text: str) -> list[LocalMicrosoftMailboxEntry]:
    entries: list[LocalMicrosoftMailboxEntry] = []
    seen: set[str] = set()
    for raw_line in str(text or "").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("//") or line.startswith("'"):
            continue
        parts = split_xinlan_common_line(line)
        if not parts:
            continue
        email = _safe_text(parts[0] if len(parts) > 0 else "")
        if "@" not in email:
            continue

        # 兼容精简四列格式：email----password----client_id----refresh_token
        # 这类数据经常只有 Graph 凭据，但对常见邮箱域名可以安全推断 IMAP，
        # 这样在 refresh_token 失效/scope 不正确时仍可回退到 IMAP 收件。
        # 同时避免旧解析把 refresh_token 误塞进 imap_host，触发 idna label too long。
        if len(parts) == 4:
            inferred_imap_host, inferred_imap_port, inferred_imap_security = _default_imap_config_for_email(email)
            entry = LocalMicrosoftMailboxEntry(
                email=email,
                password=_safe_text(parts[1]),
                login_account=email,
                imap_host=inferred_imap_host,
                imap_port=inferred_imap_port,
                imap_security=inferred_imap_security,
                client_id=_safe_text(parts[2]),
                refresh_token=_safe_text(parts[3]),
                raw=line,
            )
        else:
            padded = parts + [""] * max(0, 19 - len(parts))
            entry = LocalMicrosoftMailboxEntry(
                email=email,
                password=_safe_text(padded[1]),
                login_account=_safe_text(padded[2]) or email,
                imap_host=_safe_text(padded[3]),
                imap_port=_safe_text(padded[4]),
                imap_account_type=_safe_text(padded[5]),
                imap_security=_safe_text(padded[6]),
                smtp_host=_safe_text(padded[7]),
                smtp_port=_safe_text(padded[8]),
                smtp_security=_safe_text(padded[9]),
                note=_safe_text(padded[10]),
                proxy_mode=_safe_text(padded[11]),
                proxy=_safe_text(padded[12]),
                label=_safe_text(padded[13]),
                recovery_email=_safe_text(padded[14]),
                recovery_password=_safe_text(padded[15]),
                client_id=_safe_text(padded[16]),
                refresh_token=_safe_text(padded[17]),
                totp_secret=_safe_text(padded[18]),
                raw=line,
            )
        if entry.key in seen:
            continue
        seen.add(entry.key)
        entries.append(entry)
    return entries


class LocalMicrosoftMailboxPool(BaseMailbox):
    """Use existing Outlook/Hotmail/Live accounts from a local text pool."""

    _lock = threading.Lock()

    def __init__(
        self,
        *,
        pool_text: str = "",
        pool_file: str = "",
        state_file: str = "",
        graph_scope: str = "",
        allow_reuse: bool = False,
        proxy: str = None,
    ):
        self.pool_text = str(pool_text or "")
        self.pool_file = str(pool_file or "").strip()
        self.state_file = Path(state_file or DEFAULT_STATE_FILE)
        self.graph_scope = str(graph_scope or DEFAULT_GRAPH_SCOPE).strip()
        self.allow_reuse = bool(allow_reuse)
        normalized_proxy = _sanitize_proxy_url(proxy) if proxy else ""
        self.proxy = {"http": normalized_proxy, "https": normalized_proxy} if normalized_proxy else None

    @classmethod
    def from_config(cls, config: dict) -> "LocalMicrosoftMailboxPool":
        return cls(
            pool_text=config.get("local_ms_pool_text", ""),
            pool_file=config.get("local_ms_pool_file", ""),
            state_file=config.get("local_ms_pool_state_file", ""),
            graph_scope=config.get("local_ms_graph_scope", ""),
            allow_reuse=_truthy(config.get("local_ms_pool_allow_reuse")),
            proxy=config.get("proxy") or None,
        )

    def _load_pool_text(self) -> str:
        chunks: list[str] = []
        if self.pool_text.strip():
            chunks.append(self.pool_text)
        if self.pool_file:
            path = Path(self.pool_file).expanduser()
            if not path.exists():
                raise RuntimeError(f"本地微软邮箱池文件不存在: {path}")
            chunks.append(path.read_text(encoding="utf-8-sig"))
        combined = "\n".join(chunks)
        if not combined.strip():
            raise RuntimeError("本地微软邮箱池为空，请粘贴心蓝通用格式或配置文件路径")
        return combined

    def _entries(self) -> list[LocalMicrosoftMailboxEntry]:
        entries = parse_xinlan_common_rows(self._load_pool_text())
        if not entries:
            raise RuntimeError("本地微软邮箱池未解析到有效邮箱")
        return entries

    def _state(self) -> dict:
        try:
            return json.loads(self.state_file.read_text(encoding="utf-8"))
        except Exception:
            return {"used": {}}

    def _save_state(self, state: dict) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def _source_id(self) -> str:
        material = f"{self.pool_file}\n{self.pool_text}".encode("utf-8")
        return hashlib.sha256(material).hexdigest()[:16]

    def _reserve(self, entry: LocalMicrosoftMailboxEntry) -> None:
        if self.allow_reuse:
            return
        state = self._state()
        used = dict(state.get("used") or {})
        used[entry.key] = {
            "email": entry.email,
            "reserved_at": datetime.now(timezone.utc).isoformat(),
            "source_id": self._source_id(),
        }
        state["used"] = used
        self._save_state(state)

    def _available_entry(self) -> LocalMicrosoftMailboxEntry:
        entries = self._entries()
        state = self._state()
        used = set((state.get("used") or {}).keys())
        for entry in entries:
            if self.allow_reuse or entry.key not in used:
                return entry
        raise RuntimeError(f"本地微软邮箱池已用尽: total={len(entries)}")

    def peek_email(self) -> str:
        return self._available_entry().email

    def get_email(self) -> MailboxAccount:
        with self._lock:
            entry = self._available_entry()
            self._reserve(entry)

        credentials = entry.credentials()
        credentials = {key: value for key, value in credentials.items() if value}
        return MailboxAccount(
            email=entry.email,
            account_id=entry.key,
            extra={
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "local_ms_pool",
                    "login_identifier": entry.login_account or entry.email,
                    "display_name": entry.email,
                    "credentials": credentials,
                    "metadata": {
                        "source": "xinlan_common",
                        "has_graph_refresh_token": bool(entry.graph_ready),
                        "has_imap_config": bool(entry.imap_ready),
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "local_ms_pool",
                    "resource_type": "mailbox",
                    "resource_identifier": entry.key,
                    "handle": entry.email,
                    "display_name": entry.email,
                    "metadata": {
                        "email": entry.email,
                        "source": "xinlan_common",
                        "reserved": not self.allow_reuse,
                    },
                },
            },
        )

    def _entry_for_account(self, account: MailboxAccount) -> LocalMicrosoftMailboxEntry:
        account_email = str(getattr(account, "email", "") or "").strip().lower()
        extra = dict(getattr(account, "extra", {}) or {})
        provider_account = dict(extra.get("provider_account") or {})
        credentials = dict(provider_account.get("credentials") or {})
        if credentials:
            return LocalMicrosoftMailboxEntry(
                email=str(credentials.get("email") or account.email or ""),
                password=str(credentials.get("password") or ""),
                login_account=str(credentials.get("login_account") or account.email or ""),
                imap_host=str(credentials.get("imap_host") or ""),
                imap_port=str(credentials.get("imap_port") or ""),
                imap_account_type=str(credentials.get("imap_account_type") or ""),
                imap_security=str(credentials.get("imap_security") or ""),
                client_id=str(credentials.get("client_id") or ""),
                refresh_token=str(credentials.get("refresh_token") or ""),
                recovery_email=str(credentials.get("recovery_email") or ""),
                recovery_password=str(credentials.get("recovery_password") or ""),
                totp_secret=str(credentials.get("totp_secret") or ""),
            )

        for entry in self._entries():
            if entry.key == account_email:
                return entry
        raise RuntimeError(f"本地微软邮箱池未找到账号: {getattr(account, 'email', '')}")

    @staticmethod
    def _decode_mime(value: str) -> str:
        parts = []
        for raw, charset in decode_header(value or ""):
            if isinstance(raw, bytes):
                parts.append(raw.decode(charset or "utf-8", errors="replace"))
            else:
                parts.append(str(raw or ""))
        return "".join(parts)

    @staticmethod
    def _message_id(mail: dict) -> str:
        return str(mail.get("id") or mail.get("internetMessageId") or mail.get("receivedDateTime") or "")

    @staticmethod
    def _message_text(mail: dict) -> str:
        body = mail.get("body") or {}
        return " ".join(
            str(value or "")
            for value in (
                mail.get("subject"),
                mail.get("bodyPreview"),
                body.get("content") if isinstance(body, dict) else "",
            )
        )

    def _graph_access_token(self, entry: LocalMicrosoftMailboxEntry) -> str:
        if not entry.graph_ready:
            raise RuntimeError(f"微软邮箱缺少 Client Id 或刷新令牌: {entry.email}")
        try:
            response = requests.post(
                GRAPH_TOKEN_URL,
                data={
                    "client_id": entry.client_id,
                    "grant_type": "refresh_token",
                    "refresh_token": entry.refresh_token,
                    "scope": self.graph_scope,
                },
                proxies=self.proxy,
                timeout=25,
            )
        except Exception as exc:
            proxy_desc = self.proxy.get("https") if self.proxy else "<none>"
            raise RuntimeError(
                f"Microsoft token 请求失败: email={entry.email} proxy={proxy_desc} error={exc}"
            ) from exc
        if response.status_code != 200:
            raise RuntimeError(f"Microsoft refresh_token 换 access_token 失败: HTTP {response.status_code} {response.text[:200]}")
        token = str((response.json() or {}).get("access_token") or "").strip()
        if not token:
            raise RuntimeError("Microsoft refresh_token 响应缺少 access_token")
        return token

    def _graph_messages(self, entry: LocalMicrosoftMailboxEntry) -> list[dict]:
        token = self._graph_access_token(entry)
        response = requests.get(
            GRAPH_MESSAGES_URL,
            headers={"authorization": f"Bearer {token}", "accept": "application/json"},
            params={
                "$top": "25",
                "$orderby": "receivedDateTime desc",
                "$select": "id,subject,bodyPreview,receivedDateTime,from,toRecipients,body",
            },
            proxies=self.proxy,
            timeout=25,
        )
        if response.status_code != 200:
            raise RuntimeError(f"Microsoft Graph 读取邮件失败: HTTP {response.status_code} {response.text[:200]}")
        payload = response.json() or {}
        return list(payload.get("value") or [])

    def _imap_connect(self, entry: LocalMicrosoftMailboxEntry):
        try:
            host = _normalize_host(entry.imap_host, field_name=f"IMAP 主机({entry.email})")
        except Exception as exc:
            raise RuntimeError(f"IMAP 配置非法: {exc}") from exc
        port = int(entry.imap_port or 993)
        security = entry.imap_security.lower()
        if port == 993 or "ssl" in security:
            return imaplib.IMAP4_SSL(host, port, ssl_context=ssl.create_default_context())
        conn = imaplib.IMAP4(host, port)
        if "tls" in security:
            conn.starttls(ssl_context=ssl.create_default_context())
        return conn

    def _imap_messages(self, entry: LocalMicrosoftMailboxEntry) -> list[dict]:
        if not entry.imap_ready:
            raise RuntimeError(f"微软邮箱没有可用的 Graph token，也没有 IMAP 收件配置: {entry.email}")
        conn = self._imap_connect(entry)
        messages: list[dict] = []
        try:
            conn.login(entry.login_account or entry.email, entry.password)
            conn.select("INBOX", readonly=True)
            _, msg_nums = conn.search(None, "ALL")
            ids = msg_nums[0].split() if msg_nums and msg_nums[0] else []
            for mid in reversed(ids[-30:]):
                _, data = conn.fetch(mid, "(RFC822)")
                if not data or not data[0]:
                    continue
                msg = email_lib.message_from_bytes(data[0][1])
                subject = self._decode_mime(str(msg.get("Subject", "") or ""))
                parts: list[str] = []
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() not in ("text/plain", "text/html"):
                            continue
                        payload = part.get_payload(decode=True)
                        if payload:
                            parts.append(payload.decode(part.get_content_charset() or "utf-8", errors="replace"))
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        parts.append(payload.decode(msg.get_content_charset() or "utf-8", errors="replace"))
                messages.append({
                    "id": str(msg.get("Message-ID") or mid.decode("ascii", errors="ignore")),
                    "subject": subject,
                    "bodyPreview": " ".join(parts),
                })
        finally:
            try:
                conn.logout()
            except Exception:
                pass
        return messages

    def _messages(self, account: MailboxAccount) -> list[dict]:
        entry = self._entry_for_account(account)
        errors: list[str] = []

        if entry.graph_ready:
            try:
                return self._graph_messages(entry)
            except Exception as exc:
                errors.append(f"Graph={exc}")
                if not entry.imap_ready:
                    raise RuntimeError(f"读取微软邮箱失败: {'; '.join(errors)}") from exc

        if entry.imap_ready:
            try:
                return self._imap_messages(entry)
            except Exception as exc:
                errors.append(f"IMAP={exc}")
                raise RuntimeError(f"读取微软邮箱失败: {'; '.join(errors)}") from exc

        detail = "; ".join(errors) if errors else "缺少 Graph token 与 IMAP 收件配置"
        raise RuntimeError(f"微软邮箱没有可用读取方式: {entry.email} ({detail})")

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            return {self._message_id(mail) for mail in self._messages(account) if self._message_id(mail)}
        except Exception:
            return set()

    @staticmethod
    def _clean_search_text(text: str) -> str:
        cleaned = re.sub(r"<style[^>]*>.*?</style>", " ", text, flags=re.I | re.S)
        cleaned = re.sub(r"<script[^>]*>.*?</script>", " ", cleaned, flags=re.I | re.S)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", " ", cleaned)
        return cleaned

    def wait_for_code(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: set = None,
        code_pattern: str = None,
    ) -> str:
        seen = set(before_ids or [])
        pattern = re.compile(code_pattern or r"(?<!#)(?<!\d)(\d{4,6})(?!\d)")
        start = time.time()
        while time.time() - start < timeout:
            for mail in self._messages(account):
                mid = self._message_id(mail)
                if mid and mid in seen:
                    continue
                if mid:
                    seen.add(mid)
                text = self._clean_search_text(self._message_text(mail))
                if keyword and keyword.lower() not in text.lower():
                    continue
                match = pattern.search(text)
                if match:
                    return match.group(1) if match.groups() else match.group(0)
            time.sleep(5)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: set = None,
    ) -> str:
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            for mail in self._messages(account):
                mid = self._message_id(mail)
                if mid and mid in seen:
                    continue
                if mid:
                    seen.add(mid)
                link = _extract_verification_link(self._message_text(mail), keyword)
                if link:
                    return link
            time.sleep(5)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")
