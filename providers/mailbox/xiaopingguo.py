"""灏忚嫻鏋滈偖浠舵湇鍔?(apple.882263.xyz) Mailbox Provider."""
from __future__ import annotations

import random
import re
import string
import sys
import time
import hashlib
import html
from datetime import datetime, timezone
import requests
from dataclasses import dataclass
from urllib.parse import urlencode

from core.base_mailbox import BaseMailbox, MailboxAccount, _extract_verification_link


DEFAULT_API_BASE = "https://apple.882263.xyz"


def _short(value: object, limit: int = 160) -> str:
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    return text[:limit] + ("..." if len(text) > limit else "")


def _valid_code(code: str) -> bool:
    text = str(code or "").strip()
    if not re.fullmatch(r"\d{6}", text):
        return False
    if text == "000000" or len(set(text)) == 1:
        return False
    return True


@dataclass
class XiaoPingGuoConfig:
    """XiaoPingGuo mailbox service config."""
    refresh_token: str
    client_id: str
    email: str
    api_base: str = DEFAULT_API_BASE
    send_password: str = ""  # 鍙€夛紝濡傛灉API鍚敤浜嗗彂閫佸瘑鐮侀獙璇?
    @classmethod
    def from_extra(cls, extra: dict) -> "XiaoPingGuoConfig":
        return cls(
            refresh_token=str(extra.get("xiaopingguo_refresh_token", "")).strip(),
            client_id=str(extra.get("xiaopingguo_client_id", "")).strip(),
            email=str(extra.get("xiaopingguo_email", "")).strip(),
            api_base=str(extra.get("xiaopingguo_api_base", DEFAULT_API_BASE)).strip() or DEFAULT_API_BASE,
            send_password=str(extra.get("xiaopingguo_send_password", "")).strip(),
        )

    def validate(self) -> None:
        if not self.refresh_token:
            raise ValueError("灏忚嫻鏋滈偖浠舵湇鍔￠渶瑕?refresh_token")
        if not self.client_id:
            raise ValueError("灏忚嫻鏋滈偖浠舵湇鍔￠渶瑕?client_id")
        if not self.email:
            raise ValueError("灏忚嫻鏋滈偖浠舵湇鍔￠渶瑕?email")


class XiaoPingGuoMailbox(BaseMailbox):
    """Mailbox provider for apple.882263.xyz."""






    def __init__(
        self,
        refresh_token: str = "",
        client_id: str = "",
        email: str = "",
        api_base: str = DEFAULT_API_BASE,
        send_password: str = "",
        proxy: str | None = None,
    ):
        self.config = XiaoPingGuoConfig(
            refresh_token=refresh_token,
            client_id=client_id,
            email=email,
            api_base=api_base or DEFAULT_API_BASE,
            send_password=send_password,
        )
        self.config.validate()
        
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        
        # 鐢熸垚闅忔満鍒悕
        self._alias_email = self._generate_alias()

    def _generate_alias(self) -> str:
        """Generate a random plus-alias email."""



        main_email = self.config.email
        if "@" not in main_email:
            return main_email
        
        local_part, domain = main_email.rsplit("@", 1)
        
        # 鐢熸垚6浣嶉殢鏈哄瓧绗︼紙瀛楁瘝+鏁板瓧锛?        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        random_suffix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=6))
        
        # 缁勫悎鍒悕: 涓婚偖绠卞墠缂€ + "+" + 闅忔満鍚庣紑
        alias_local = f"{local_part}+{random_suffix}"
        alias_email = f"{alias_local}@{domain}"
        
        return alias_email

    def _make_url(self, endpoint: str, params: dict | None = None) -> str:
        """鏋勫缓璇锋眰URL"""
        base = self.config.api_base.rstrip("/")
        url = f"{base}{endpoint}"
        if params:
            query = urlencode({k: v for k, v in params.items() if v is not None})
            url = f"{url}?{query}"
        return url

    def _normalize_mail(self, raw: object) -> dict | None:
        """Normalize the many response shapes used by /api/mail-new."""
        if not raw:
            return None
        if isinstance(raw, list):
            return self._normalize_mail(raw[0] if raw else None)
        if not isinstance(raw, dict):
            return None

        # Common wrappers: {"data": mail}, {"mail": mail}, {"result": mail}.
        for key in ("data", "mail", "message", "result", "email"):
            value = raw.get(key)
            if isinstance(value, (dict, list)):
                normalized = self._normalize_mail(value)
                if normalized:
                    return normalized

        subject = raw.get("subject") or raw.get("title") or raw.get("mail_subject") or ""
        body = (
            raw.get("body")
            or raw.get("content")
            or raw.get("html")
            or raw.get("text")
            or raw.get("mail_text")
            or raw.get("mail_html")
            or ""
        )
        preview = raw.get("bodyPreview") or raw.get("preview") or raw.get("snippet") or raw.get("summary") or ""
        sender = raw.get("sender") or raw.get("from") or raw.get("from_email") or raw.get("mail_from") or ""

        if isinstance(body, dict):
            body = body.get("content") or body.get("html") or body.get("text") or str(body)
        if isinstance(sender, dict):
            sender = (
                sender.get("email")
                or sender.get("address")
                or sender.get("emailAddress", {}).get("address")
                or sender.get("name")
                or str(sender)
            )

        normalized = dict(raw)
        normalized["subject"] = str(subject or "")
        normalized["body"] = str(body or "")
        normalized["bodyPreview"] = str(preview or "")
        normalized["sender"] = str(sender or "")
        for key in ("code", "verification_code", "verificationCode", "otp", "captcha", "mail_code"):
            value = raw.get(key)
            if value not in (None, ""):
                normalized[key] = str(value).strip()
        if normalized["subject"] or normalized["body"] or normalized["bodyPreview"]:
            return normalized
        return None

    def _safe_log(self, message: str) -> None:
        print(message, file=sys.stderr, flush=True)

    def _log(self, message: str, log_fn=None) -> None:
        self._safe_log(message)
        if log_fn:
            try:
                log_fn(message)
            except Exception:
                pass

    def _get_latest_mail(self, mailbox: str = "INBOX", log_fn=None) -> dict | None:
        """Fetch the latest mail from one mailbox folder."""
        params = {
            "refresh_token": self.config.refresh_token,
            "client_id": self.config.client_id,
            "email": self.config.email,  # 蹇呴』浣跨敤涓婚偖绠?            "mailbox": mailbox,
            "response_type": "json",
        }
        url = self._make_url("/api/mail-new", params)

        try:
            self._log(f"馃寪 [XiaoPingGuo] 璇锋眰API: /api/mail-new, 閭={self.config.email}, 鏂囦欢澶?{mailbox}", log_fn)
            response = self._session.get(url, timeout=30)
            response.raise_for_status()
            try:
                data = response.json()
            except Exception:
                data = {"body": response.text}

            mail = self._normalize_mail(data)
            if mail:
                self._log(
                    f"鉁?[XiaoPingGuo] API杩斿洖閭欢: 涓婚='{_short(mail.get('subject'), 80)}', "
                    f"鍙戜欢浜?'{_short(mail.get('sender'), 80)}', body_len={len(str(mail.get('body') or ''))}",
                    log_fn,
                )
                return mail

            keys = ",".join(data.keys()) if isinstance(data, dict) else type(data).__name__
            self._log(f"鈿狅笍 [XiaoPingGuo] API鏈В鏋愬埌閭欢: type={type(data).__name__}, keys={keys}, preview={_short(data)}", log_fn)
            return None
        except requests.exceptions.RequestException as e:
            self._log(f"鉂?[XiaoPingGuo] 鑾峰彇閭欢澶辫触: {e}", log_fn)
            return None

    def _get_all_mails(self, mailbox: str = "INBOX", log_fn=None) -> list[dict]:
        """Fetch all mails from one mailbox folder."""
        params = {
            "refresh_token": self.config.refresh_token,
            "client_id": self.config.client_id,
            "email": self.config.email,
            "mailbox": mailbox,
        }
        url = self._make_url("/api/mail-all", params)
        
        try:
            self._log(f"馃寪 [XiaoPingGuo] 璇锋眰API: /api/mail-all, 閭={self.config.email}, 鏂囦欢澶?{mailbox}", log_fn)
            response = self._session.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()
            items = None
            if isinstance(data, list):
                items = data
            elif isinstance(data, dict):
                raw_items = data.get("data")
                if isinstance(raw_items, list):
                    items = raw_items
                elif isinstance(raw_items, dict):
                    for key in ("messages", "items", "list", "mails"):
                        if isinstance(raw_items.get(key), list):
                            items = raw_items.get(key)
                            break
            if not items:
                self._log(f"鈿狅笍 [XiaoPingGuo] /api/mail-all 鏈繑鍥炲彲瑙ｆ瀽閭欢鍒楄〃: {_short(data, 500)}", log_fn)
                return []
            mails = [mail for mail in (self._normalize_mail(item) for item in items) if mail]
            self._log(f"鉁?[XiaoPingGuo] /api/mail-all 杩斿洖 {len(mails)} 灏佸彲瑙ｆ瀽閭欢", log_fn)
            return mails
        except Exception as e:
            self._log(f"鉂?[XiaoPingGuo] 鑾峰彇鍏ㄩ儴閭欢澶辫触({mailbox}): {e}", log_fn)
            return []

    def _clear_inbox(self) -> dict:
        """Clear inbox."""
        params = {
            "refresh_token": self.config.refresh_token,
            "client_id": self.config.client_id,
            "email": self.config.email,
        }
        url = self._make_url("/api/process-inbox", params)
        
        try:
            response = self._session.get(url, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"娓呯┖鏀朵欢绠卞け璐? {e}")

    def _clear_junk(self) -> dict:
        """Clear junk."""
        params = {
            "refresh_token": self.config.refresh_token,
            "client_id": self.config.client_id,
            "email": self.config.email,
        }
        url = self._make_url("/api/process-junk", params)
        
        try:
            response = self._session.get(url, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"娓呯┖鍨冨溇绠卞け璐? {e}")

    def clear_mailboxes(self, log_fn=None) -> None:
        """Clear inbox and junk before requesting a fresh OTP."""
        try:
            self._log("馃Ч [XiaoPingGuo] 姝ｅ湪娓呯┖ INBOX 鍘嗗彶閭欢...", log_fn)
            self._clear_inbox()
        except Exception as exc:
            self._log(f"鈿狅笍 [XiaoPingGuo] 娓呯┖ INBOX 澶辫触: {exc}", log_fn)
        try:
            self._log("馃Ч [XiaoPingGuo] 姝ｅ湪娓呯┖ Junk 鍘嗗彶閭欢...", log_fn)
            self._clear_junk()
        except Exception as exc:
            self._log(f"鈿狅笍 [XiaoPingGuo] 娓呯┖ Junk 澶辫触: {exc}", log_fn)

    def _extract_code_from_mail(self, mail: dict, code_pattern: str | None = None) -> str | None:
        """Extract a verification code from one mail item."""
        if not mail:
            return None

        mail = self._normalize_mail(mail) or mail
        for key in ("code", "verification_code", "verificationCode", "otp", "captcha", "mail_code"):
            value = str(mail.get(key) or "").strip()
            match = re.search(r"(?<!\d)(\d{6})(?!\d)", value)
            if match:
                code = match.group(1)
                if not _valid_code(code):
                    continue
                self._safe_log(f"[XiaoPingGuo] 浣跨敤 API 璇嗗埆瀛楁 {key} 鎻愬彇楠岃瘉鐮? {code}")
                return code
        raw_text = f"{mail.get('subject', '')} {mail.get('body', '')} {mail.get('bodyPreview', '')}"
        text = html.unescape(raw_text)
        text = re.sub(r"(?is)<(script|style).*?>.*?</\\1>", " ", text)
        text = re.sub(r"(?is)<[^>]+>", " ", text)
        text = re.sub(r"#(?:[0-9a-fA-F]{6,8})\\b", " ", text)
        text = re.sub(r"\\s+", " ", text).strip()

        semantic_patterns = [
            r"(?:temporary\s+)?(?:verification|verify|login|one[-\s]*time|otp)\s+code[^\d]{0,120}(\d{6})",
            r"(?:your\s+openai\s+code\s+is)[^\d]{0,40}(\d{6})",
            r"(?:chatgpt\s+login\s+code)[^\d]{0,120}(\d{6})",
            r"(?:aws|amazon|builder\s+id)[^\d]{0,160}(\d{6})",
            r"(?:codigo|código|verificacion|verificación)[^\d]{0,120}(\d{6})",
        ]
        for pattern in semantic_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                code = match.group(1)
                if not _valid_code(code):
                    continue
                self._safe_log(f"馃敇 [XiaoPingGuo] 浣跨敤璇箟妯″紡 '{pattern}' 鎻愬彇鍒伴獙璇佺爜: {code}")
                return code

        # 浣跨敤鑷畾涔夋鍒欐垨灏濊瘯澶氱榛樿妯″紡
        if code_pattern:
            match = re.search(code_pattern, text)
            if match:
                code = match.group(1) if match.groups() else match.group(0)
                if _valid_code(code):
                    return code

        patterns = [
            r"(?<!#)(?<!\d)(\d{6})(?!\d)",
            r"\b(\d{6})\b",
            r"code[:\s]*(\d{6})",
            r"(?:code|verification|otp)[:\s]*(\d{4,8})",
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                code = match.group(1) if match.groups() else match.group(0)
                if not _valid_code(code):
                    continue
                self._safe_log(f"馃敘 [XiaoPingGuo] 浣跨敤妯″紡 '{pattern}' 鎻愬彇鍒伴獙璇佺爜: {code}")
                return code

        self._safe_log(f"鈿狅笍 [XiaoPingGuo] 鏈兘鎻愬彇楠岃瘉鐮侊紝鏂囨湰棰勮: {_short(text, 220)}")
        return None

    def _extract_link_from_mail(self, mail: dict, keyword: str = "") -> str | None:
        """Extract a verification link from one mail item."""
        if not mail:
            return None
        mail = self._normalize_mail(mail) or mail
        text = f"{mail.get('subject', '')} {mail.get('body', '')} {mail.get('bodyPreview', '')}"
        return _extract_verification_link(text, keyword)

    def _mail_fingerprint(self, mail: dict | None, mailbox: str = "") -> str:
        mail = self._normalize_mail(mail) or {}
        text = "||".join(
            [
                str(mailbox or ""),
                str(mail.get("subject") or ""),
                str(mail.get("sender") or ""),
                str(mail.get("bodyPreview") or ""),
                str(mail.get("body") or "")[:4000],
            ]
        )
        if not text.strip("|"):
            return ""
        return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()

    def _mail_id(self, mail: dict | None) -> str:
        """Build a stable mail id."""
        if not mail:
            return ""
        # 浣跨敤 receivedDateTime 鎴?internetMessageId 浣滀负鍞竴鏍囪瘑
        real_id = str(mail.get("id") or mail.get("internetMessageId") or "")
        return real_id or self._mail_fingerprint(mail)

    def _mail_epoch(self, mail: dict | None) -> float:
        """Parse provider mail time for new-mail detection."""
        if not mail:
            return 0.0
        raw = (
            mail.get("date")
            or mail.get("receivedDateTime")
            or mail.get("sentDateTime")
            or mail.get("createdAt")
            or ""
        )
        text = str(raw or "").strip()
        if not text:
            return 0.0
        try:
            return float(text)
        except Exception:
            pass
        normalized = text.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized).timestamp()
        except Exception:
            return 0.0

    # 鈹€鈹€ BaseMailbox 鎺ュ彛瀹炵幇 鈹€鈹€

    def get_email(self) -> MailboxAccount:
        """Return generated plus-alias mailbox account."""

        return MailboxAccount(
            email=self._alias_email,
            account_id=self.config.email,
            extra={
                "mailbox_provider_key": "xiaopingguo_api",
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "xiaopingguo",
                    "login_identifier": self._alias_email,
                    "display_name": self._alias_email,
                    "credentials": {
                        "client_id": self.config.client_id,
                        "refresh_token": self.config.refresh_token[:20] + "..." if len(self.config.refresh_token) > 20 else self.config.refresh_token,
                    },
                    "metadata": {
                        "api_base": self.config.api_base,
                        "main_email": self.config.email,
                        "alias_email": self._alias_email,
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "xiaopingguo",
                    "resource_type": "mailbox",
                    "resource_identifier": self.config.email,
                    "handle": self._alias_email,
                    "display_name": self._alias_email,
                    "metadata": {
                        "main_email": self.config.email,
                        "alias_email": self._alias_email,
                        "api_base": self.config.api_base,
                    },
                },
            },
        )

    def peek_email(self) -> str:
        """Return current generated plus-alias email."""
        return self._alias_email

    def get_current_ids(self, account: MailboxAccount) -> set:
        """Return current mail fingerprints for old-mail filtering."""
        seen: set[str] = set()
        for mailbox in ("INBOX", "Junk"):
            try:
                mails = self._get_all_mails(mailbox)
                if mails:
                    for mail in mails:
                        mail_id = self._mail_id(mail) or self._mail_fingerprint(mail, mailbox)
                        if mail_id:
                            seen.add(mail_id)
                    continue
                mail = self._get_latest_mail(mailbox)
                mail_id = self._mail_id(mail) or self._mail_fingerprint(mail, mailbox)
                if mail_id:
                    seen.add(mail_id)
            except Exception:
                continue
        return seen

    def wait_for_code(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: set = None,
        code_pattern: str = None,
        log_fn=None,
    ) -> str:
        """Wait for and return a verification code."""

        # 寮哄埗杈撳嚭鍒?stderr 纭繚鍙
        self._log("=" * 60, log_fn)
        self._log("馃攧 [XiaoPingGuo] 寮€濮嬬瓑寰呴獙璇佺爜", log_fn)
        self._log("=" * 60, log_fn)

        start_time = time.time()
        main_email = account.account_id
        alias_email = account.email

        self._log(f"馃摟 [XiaoPingGuo] 涓婚偖绠?{main_email}, 鍒悕={alias_email}", log_fn)
        self._log(f"馃攳 [XiaoPingGuo] 鍏抽敭璇?{keyword}, 瓒呮椂={timeout}s", log_fn)
        
        # 鍑嗗鍏抽敭璇嶅垪琛紙涓ユ牸鍖归厤浼樺厛锛屽鏉惧尮閰嶅厹搴曪級
        primary_keywords = []
        fallback_keywords = []
        if keyword:
            primary_keywords = keyword if isinstance(keyword, list) else [k.strip() for k in str(keyword).split(",") if k.strip()]
            lower_keywords = [k.lower() for k in primary_keywords]
            if "openai" in lower_keywords or "chatgpt" in lower_keywords:
                fallback_keywords.extend(["OpenAI", "noreply@tm.openai.com", "verification code"])

        self._log(f"馃摗 [XiaoPingGuo] API璇锋眰閭: {self.config.email}", log_fn)
        self._log(f"馃攽 [XiaoPingGuo] 涓ユ牸鍏抽敭璇? {primary_keywords}", log_fn)
        self._log(f"馃攽 [XiaoPingGuo] 鍏滃簳鍏抽敭璇? {fallback_keywords}", log_fn)

        check_count = 0
        seen_ids = set(before_ids or [])
        account_extra = getattr(account, "extra", None) or {}
        snapshot_epoch = float(account_extra.get("_before_mail_epoch") or 0.0)
        snapshot_iso = str(account_extra.get("_before_mail_iso") or "")
        grace_seconds = int(account_extra.get("_before_mail_grace_seconds") or 8)
        max_empty_rounds = int(account_extra.get("_xiaopingguo_max_empty_rounds") or 60)
        empty_rounds = 0
        if snapshot_epoch:
            self._log(
                f"鈴憋笍 [XiaoPingGuo] 鏂伴偖浠跺垽瀹氭椂闂寸嚎: snapshot={snapshot_iso or snapshot_epoch}, grace={grace_seconds}s",
                log_fn,
            )
        while time.time() - start_time < timeout:
            check_count += 1

            # 涓€娆℃€ц幏鍙栨墍鏈夐偖浠跺苟瀵规瘮蹇収
            candidates: list[tuple[int, str, dict, str, str, float, bool]] = []
            for mailbox in ["INBOX", "Junk"]:
                try:
                    # 璋冭瘯锛氭墦鍗板師濮嬮偖浠舵暟閲?                    self._log(f"馃摤 [{mailbox}] 姝ｅ湪鑾峰彇閭欢...", log_fn)
                    mails = self._get_all_mails(mailbox, log_fn=log_fn)
                    self._log(f"馃摤 [{mailbox}] 鎬婚偖浠舵暟: {len(mails) if mails else 0}", log_fn)
                    
                    if not mails:
                        latest_mail = self._get_latest_mail(mailbox, log_fn=log_fn)
                        mails = [latest_mail] if latest_mail else []
                        self._log(f"馃摤 [{mailbox}] 闄嶇骇鍒版渶鏂伴偖浠? {len(mails)}", log_fn)
                    
                    new_count = 0
                    for index, mail in enumerate(mails):
                        if not mail:
                            continue
                        mail_id = self._mail_id(mail) or self._mail_fingerprint(mail, mailbox)
                        mail_epoch = self._mail_epoch(mail)
                        is_new = mail_id not in seen_ids
                        if not is_new:
                            continue
                        subject = mail.get('subject', '')
                        sender = mail.get('sender', '') or ''
                        text = f"{mail.get('subject', '')} {mail.get('bodyPreview', '')} {sender}"
                        candidates.append((index, mailbox, mail, text, mail_id, mail_epoch, is_new))
                        new_count += 1
                    if new_count == 0:
                        if snapshot_epoch:
                            self._log(
                                f"鈴笍 [XiaoPingGuo] {mailbox} 娌℃湁鍙戠幇 snapshot 涔嬪悗鐨勬柊閭欢 "
                                f"(褰撳墠鎬绘暟={len(mails)}, snapshot={snapshot_iso or snapshot_epoch})",
                                log_fn,
                            )
                        else:
                            self._log(f"鈴笍 [XiaoPingGuo] {mailbox} 娌℃湁鍙戠幇蹇収涔嬪鐨勬柊閭欢", log_fn)
                    else:
                        self._log(f"馃摤 [XiaoPingGuo] {mailbox} 鍙戠幇 {new_count} 灏佹柊閭欢鍊欓€?(褰撳墠鎬绘暟={len(mails)})", log_fn)
                except Exception as e:
                    self._log(f"鉂?[XiaoPingGuo] 妫€鏌?{mailbox} 鍑洪敊: {e}", log_fn)
                    import traceback
                    traceback.print_exc()
                    continue

            candidates.sort(key=lambda item: item[0])
            for keyword_group, label in ((primary_keywords, "primary"), (fallback_keywords, "fallback")):
                for order, mailbox, mail, text, mail_id, mail_epoch, is_new in candidates:
                    # 濡傛灉璁剧疆浜嗗揩鐓ф椂闂达紝鍙帴鍙楀揩鐓т箣鍚庣殑閭欢
                    if False:
                        continue
                    # 濡傛灉娌℃湁璁剧疆蹇収鏃堕棿锛屼絾閭欢ID宸茬粡鍦?seen_ids 涓紝涔熻烦杩囷紙闃叉閲嶅浣跨敤鍚屼竴灏侀偖浠讹級
                    if False:
                        continue
                    if keyword_group:
                        text_lower = text.lower()
                        matched = any(k.lower() in text_lower for k in keyword_group)
                        if not matched:
                            continue
                        self._log(f"鉁?[XiaoPingGuo] {label}鍖归厤鎴愬姛: {mailbox}", log_fn)
                    subject = mail.get('subject', '')
                    stamp = datetime.fromtimestamp(mail_epoch, timezone.utc).isoformat().replace("+00:00", "Z") if mail_epoch else "unknown"
                    self._log(
                        f"馃摠 [XiaoPingGuo] 閲囩敤鍊欓€夐偖浠? {mailbox} / '{_short(subject, 80)}' "
                        f"(provider_order={order + 1}, provider_date={stamp}, new_by_snapshot={is_new})",
                        log_fn,
                    )

                    code = self._extract_code_from_mail(mail, code_pattern)
                    if code:
                        if mail_id:
                            seen_ids.add(mail_id)
                        self._log(f"馃帀 [XiaoPingGuo] 鎴愬姛鎻愬彇楠岃瘉鐮? {code} (repr={repr(code)})", log_fn)
                        self._log(f"馃攳 [XiaoPingGuo] 鍗冲皢杩斿洖楠岃瘉鐮侊紝type={type(code).__name__}, len={len(code) if isinstance(code, str) else 'N/A'}", log_fn)
                        return code

            # Fallback: if keywords miss, try every snapshot-new message in
            # provider order. Do not use provider dates for filtering.
            if candidates:
                self._log("[XiaoPingGuo] 关键词未命中，尝试快照外最新邮件兜底", log_fn)
                for order, mailbox, mail, text, mail_id, mail_epoch, is_new in candidates:
                    subject = mail.get("subject", "")
                    stamp = datetime.fromtimestamp(mail_epoch, timezone.utc).isoformat().replace("+00:00", "Z") if mail_epoch else "unknown"
                    self._log(
                        f"[XiaoPingGuo] 兜底尝试: {mailbox}#{order + 1} / '{_short(subject, 80)}' (provider_date={stamp})",
                        log_fn,
                    )
                    preview_text = text[:200] if text else ""
                    self._log(f"[XiaoPingGuo] 邮件内容预览: {_short(preview_text, 200)}", log_fn)

                    code = self._extract_code_from_mail(mail, code_pattern)
                    if code:
                        if mail_id:
                            seen_ids.add(mail_id)
                        self._log(f"[XiaoPingGuo] 兜底机制成功提取验证码: {code}", log_fn)
                        return code
                self._log("[XiaoPingGuo] 兜底机制未找到验证码", log_fn)

            if candidates:
                empty_rounds = 0
                self._log("鈴?[XiaoPingGuo] 鏈疆鏈懡涓柊楠岃瘉鐮侊紝缁х画绛夊緟...", log_fn)
            else:
                self._log("馃攧 [XiaoPingGuo] 娌℃湁鏂伴偖浠讹紝缁х画绛夊緟...", log_fn)

            time.sleep(5)
        
        raise TimeoutError(f"绛夊緟楠岃瘉鐮佽秴鏃?({timeout}s)")

    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: set = None,
    ) -> str:
        """Wait for and return a verification link."""

        seen_ids = set(before_ids or [])
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            for mailbox in ["INBOX", "Junk"]:
                try:
                    mails = self._get_all_mails(mailbox)
                    for mail in mails:
                        mail_id = self._mail_id(mail)
                        if mail_id and mail_id in seen_ids:
                            continue
                        seen_ids.add(mail_id)
                        
                        link = self._extract_link_from_mail(mail, keyword)
                        if link:
                            return link
                except Exception:
                    continue
            
            time.sleep(5)
        
        raise TimeoutError(f"绛夊緟楠岃瘉閾炬帴瓒呮椂 ({timeout}s)")

