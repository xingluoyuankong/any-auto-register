"""注册身份提供者抽象。"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from core.email.domain_guard import mailbox_domain_reject_reason


IDENTITY_PROVIDER_ALIASES = {
    "": "mailbox",
    "email": "mailbox",
    "mail": "mailbox",
    "mailbox": "mailbox",
    "oauth": "oauth_browser",
    "oauth_browser": "oauth_browser",
    "oauth_manual": "oauth_browser",   # backward-compat
    "manual_oauth": "oauth_browser",   # backward-compat
}

OAUTH_PROVIDER_ALIASES = {
    "google": "google",
    "google-oauth2": "google",
    "github": "github",
    "linkedin": "linkedin",
    "linkedin-openid": "linkedin",
    "microsoft": "microsoft",
    "windowslive": "microsoft",
    "live": "microsoft",
    "apple": "apple",
    "x": "x",
    "twitter": "x",
    "builderid": "builderid",
    "builder-id": "builderid",
    "builder_id": "builderid",
    "builder id": "builderid",
    "awsbuilderid": "builderid",
    "aws builder id": "builderid",
}


def normalize_identity_provider(value: Optional[str]) -> str:
    return IDENTITY_PROVIDER_ALIASES.get((value or "").strip().lower(), (value or "").strip().lower() or "mailbox")


def normalize_oauth_provider(value: Optional[str]) -> str:
    raw = (value or "").strip().lower()
    return OAUTH_PROVIDER_ALIASES.get(raw, raw)


@dataclass
class IdentityMaterial:
    identity_provider: str = "mailbox"
    email: str = ""
    mailbox_account: Any = None
    before_ids: set = field(default_factory=set)
    oauth_provider: str = ""
    chrome_user_data_dir: str = ""
    chrome_cdp_url: str = ""
    metadata: dict = field(default_factory=dict)

    @property
    def has_mailbox(self) -> bool:
        return self.mailbox_account is not None


class BaseIdentityProvider(ABC):
    identity_provider: str = "mailbox"

    def __init__(self, *, mailbox=None, extra: dict = None):
        self.mailbox = mailbox
        self.extra = extra or {}

    @abstractmethod
    def resolve(self, requested_email: Optional[str] = None) -> IdentityMaterial:
        ...


class MailboxIdentityProvider(BaseIdentityProvider):
    identity_provider = "mailbox"

    def resolve(self, requested_email: Optional[str] = None) -> IdentityMaterial:
        requested_email = (requested_email or "").strip()
        platform_name = str(self.extra.get("_platform_name") or "").strip()
        if requested_email:
            reject_reason = mailbox_domain_reject_reason(
                requested_email,
                platform_name=platform_name,
                extra=self.extra,
            )
            if reject_reason:
                raise ValueError(f"传入邮箱不适用于 {platform_name or '当前平台'}: {reject_reason}")
        if not self.mailbox:
            return IdentityMaterial(identity_provider=self.identity_provider, email=requested_email)

        max_domain_attempts = int(self.extra.get("mailbox_domain_max_attempts") or 20)
        last_reject_reason = ""
        mail_acct = None
        email = ""
        provider_name = getattr(self.mailbox, "provider_key", "") or getattr(self.mailbox, "__class__", type(self.mailbox)).__name__
        for attempt in range(max(1, max_domain_attempts)):
            try:
                mail_acct = self.mailbox.get_email()
            except Exception as exc:
                raise ValueError(f"邮箱 provider {provider_name} 获取邮箱失败: {exc}") from exc
            email = getattr(mail_acct, "email", "") or ""
            if requested_email:
                break
            reject_reason = mailbox_domain_reject_reason(
                email,
                platform_name=platform_name,
                extra=self.extra,
            )
            if not reject_reason:
                break
            soft_guard_enabled = str(self.extra.get("mailbox_domain_soft_guard", True)).strip().lower() not in {"0", "false", "no", "off", "否"}
            if soft_guard_enabled and attempt + 1 < max_domain_attempts:
                last_reject_reason = reject_reason
                print(f"[MailboxDomainGuard] 宽松模式跳过邮箱 {email}: {reject_reason} ({attempt + 1}/{max_domain_attempts})")
                mail_acct = None
                email = ""
                continue
            if soft_guard_enabled and attempt + 1 >= max_domain_attempts:
                print(f"[MailboxDomainGuard] 宽松模式放行邮箱 {email}: {reject_reason} ({attempt + 1}/{max_domain_attempts})")
                break
            last_reject_reason = reject_reason
            print(f"[MailboxDomainGuard] 丢弃风险邮箱 {email}: {reject_reason} ({attempt + 1}/{max_domain_attempts})")
            mail_acct = None
            email = ""

        if not requested_email and not email and last_reject_reason:
            raise ValueError(f"未获取到可用于 {platform_name or '当前平台'} 的低风险邮箱: {last_reject_reason}")
        if not requested_email and not email:
            raise ValueError(f"邮箱 provider {provider_name} 未返回可用邮箱，请检查 provider 返回值、配置或服务状态")
        if requested_email and email and requested_email != email:
            raise ValueError(f"传入邮箱 {requested_email} 与当前邮箱 provider 返回的 {email} 不一致")
        before_ids = self.mailbox.get_current_ids(mail_acct) if mail_acct else set()
        return IdentityMaterial(
            identity_provider=self.identity_provider,
            email=requested_email or email,
            mailbox_account=mail_acct,
            before_ids=before_ids,
        )


class BrowserOAuthIdentityProvider(BaseIdentityProvider):
    identity_provider = "oauth_browser"

    def resolve(self, requested_email: Optional[str] = None) -> IdentityMaterial:
        email = (requested_email or self.extra.get("oauth_email_hint", "") or "").strip()
        oauth_provider = normalize_oauth_provider(
            self.extra.get("oauth_provider") or self.extra.get("default_oauth_provider")
        )
        return IdentityMaterial(
            identity_provider=self.identity_provider,
            email=email,
            oauth_provider=oauth_provider,
            chrome_user_data_dir=self.extra.get("chrome_user_data_dir", ""),
            chrome_cdp_url=self.extra.get("chrome_cdp_url", ""),
            metadata={
                "oauth_email_hint": self.extra.get("oauth_email_hint", ""),
            },
        )


# Backward-compat alias
ManualOAuthIdentityProvider = BrowserOAuthIdentityProvider


def create_identity_provider(mode: Optional[str], *, mailbox=None, extra: dict = None) -> BaseIdentityProvider:
    normalized = normalize_identity_provider(mode)
    if normalized == "mailbox":
        return MailboxIdentityProvider(mailbox=mailbox, extra=extra)
    if normalized == "oauth_browser":
        return BrowserOAuthIdentityProvider(mailbox=mailbox, extra=extra)
    raise ValueError(f"未知 identity_provider: {mode}")
