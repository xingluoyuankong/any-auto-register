"""邮箱池基类 - 抽象临时邮箱/收件服务"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import html
import logging
import re
from urllib.parse import urlencode, urlparse

import requests
from requests.adapters import HTTPAdapter

logger = logging.getLogger(__name__)

from core.tls import insecure_request, mark_session_insecure, suppress_insecure_request_warning


def _create_high_concurrency_session(proxy: dict | None = None) -> requests.Session:
    """创建支持高并发的 Session，连接池大小为100"""
    s = requests.Session()
    adapter = HTTPAdapter(pool_connections=100, pool_maxsize=100)
    s.mount("http://", adapter)
    s.mount("https://", adapter)
    if proxy:
        s.proxies.update(proxy)
    mark_session_insecure(s)
    return s

# ── 邮箱服务默认 API 地址（统一维护，需要时在此修改） ──
DEFAULT_LAOUDO_API_URL = "https://laoudo.com/api/email"
DEFAULT_AITRE_API_URL = "https://mail.aitre.cc/api/tempmail"
DEFAULT_TEMPMAIL_LOL_API_URL = "https://api.tempmail.lol/v2"
DEFAULT_TEMPMAIL_WEB_BASE_URL = "https://web2.temp-mail.org"


@dataclass
class MailboxAccount:
    email: str
    account_id: str = ""
    extra: dict = None  # 平台额外信息


class BaseMailbox(ABC):
    @abstractmethod
    def get_email(self) -> MailboxAccount:
        """获取一个可用邮箱"""
        ...

    @abstractmethod
    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None,
                      code_pattern: str = None) -> str:
        """等待并返回验证码，code_pattern 为自定义正则（默认匹配6位数字）"""
        ...

    @abstractmethod
    def get_current_ids(self, account: MailboxAccount) -> set:
        """返回当前邮件 ID 集合（用于过滤旧邮件）"""
        ...

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        """等待并返回验证链接。默认由具体 provider 自行实现。"""
        raise NotImplementedError(f"{self.__class__.__name__} 暂不支持 wait_for_link()")

    def _extract_verification_code_grok(self, content: str) -> str:
        """从邮件内容提取验证码 (grok-register-main 策略)"""
        if not content:
            return None

        import re

        # 清理 HTML
        clean_text = re.sub(r"<[^>]+>", " ", content)
        clean_text = re.sub(r"\s+", " ", clean_text)

        # 策略1：HTML 专用样式 (OpenAI/ChatGPT)
        m = re.search(r"background-color:\s*#F3F3F3[^>]*>[\s\S]*?(\d{6})[\s\S]*?</p>", content)
        if m:
            return m.group(1)

        # 策略2：xAI 格式 (3-3 或 4-4，如 FI5-INK 或 ABCD-1234)
        # 先尝试找有上下文暗示的（优先级最高）
        m = re.search(r"(?:code|confirmation|验证码|validate|below)[:\s]+([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", clean_text, re.I)
        if m:
            return m.group(1).upper()

        # 策略3：放宽限制的连字符格式 (只要符合 3-3/4-4 且不是 HTML 实体)
        candidates = re.findall(r"([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", clean_text)
        for cand in candidates:
            if not re.search(r"[#&]", cand):  # 简单排除 HTML 实体干扰
                return cand.upper()

        # 策略4：通用 6位数字 (OpenAI 其它模板)
        for pat in [r">\s*(\d{6})\s*<", r"(?<![#&])\b(\d{6})\b"]:
            codes = re.findall(pat, content)
            for code in codes:
                if code != "177010":
                    return code

        return None


class FallbackMailbox(BaseMailbox):
    """按顺序尝试多个 provider，创建邮箱成功后固定使用同一 provider 收件。"""

    def __init__(self, providers: list[tuple[str, 'BaseMailbox']]):
        self.providers = [(str(key or "").strip(), mailbox) for key, mailbox in providers if str(key or "").strip() and mailbox]
        self._accounts: dict[str, BaseMailbox] = {}

    @staticmethod
    def _inject_provider_metadata(account: MailboxAccount, provider_key: str) -> MailboxAccount:
        account.extra = dict(account.extra or {})
        account.extra["mailbox_provider_key"] = provider_key
        provider_resource = dict((account.extra.get("provider_resource") or {}))
        if provider_resource and not provider_resource.get("provider_name"):
            provider_resource["provider_name"] = provider_key
            account.extra["provider_resource"] = provider_resource
        return account

    def _resolve_mailbox(self, account: MailboxAccount) -> BaseMailbox:
        provider_key = str((account.extra or {}).get("mailbox_provider_key") or "").strip()
        if provider_key:
            for key, mailbox in self.providers:
                if key == provider_key:
                    return mailbox
        mailbox = self._accounts.get(str(account.email or "").strip())
        if mailbox is not None:
            return mailbox
        raise RuntimeError(f"未找到邮箱 provider 上下文: {account.email}")

    def get_email(self) -> MailboxAccount:
        errors: list[str] = []
        for provider_key, mailbox in self.providers:
            try:
                print(f"[Mailbox] 尝试 provider: {provider_key}")
                account = mailbox.get_email()
                self._accounts[str(account.email or "").strip()] = mailbox
                self._inject_provider_metadata(account, provider_key)
                print(f"[Mailbox] 使用 provider 成功: {provider_key} -> {account.email}")
                return account
            except Exception as exc:
                message = str(exc).strip() or exc.__class__.__name__
                errors.append(f"{provider_key}: {message}")
                print(f"[Mailbox] provider 失败: {provider_key} -> {message}")
                continue
        raise RuntimeError("所有邮箱 provider 均创建失败: " + " | ".join(errors))

    def get_current_ids(self, account: MailboxAccount) -> set:
        return self._resolve_mailbox(account).get_current_ids(account)

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None,
                      code_pattern: str = None) -> str:
        return self._resolve_mailbox(account).wait_for_code(
            account,
            keyword=keyword,
            timeout=timeout,
            before_ids=before_ids,
            code_pattern=code_pattern,
        )

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        return self._resolve_mailbox(account).wait_for_link(
            account,
            keyword=keyword,
            timeout=timeout,
            before_ids=before_ids,
        )


def _extract_verification_link(text: str, keyword: str = "") -> str | None:
    combined = str(text or "")
    lowered = combined.lower()
    if keyword and keyword.lower() not in lowered:
        return None

    urls = [
        html.unescape(raw).rstrip(").,;")
        for raw in re.findall(r'https?://[^\s<>"\']+', combined, re.IGNORECASE)
    ]
    if not urls:
        return None

    primary_link_hints = ("verif", "confirm", "magic", "auth", "callback", "signin", "signup", "continue")
    primary_host_hints = ("tavily", "firecrawl", "clerk", "stytch", "auth", "login")
    for url in urls:
        url_lower = url.lower()
        if any(token in url_lower for token in primary_link_hints) and any(host in url_lower for host in primary_host_hints):
            return url

    verification_hints = ("verify", "verification", "confirm", "magic link", "sign in", "login", "auth", "tavily", "firecrawl")
    if not any(token in lowered for token in verification_hints):
        return None

    for url in urls:
        url_lower = url.lower()
        if any(token in url_lower for token in primary_link_hints):
            return url

    return urls[0]


def _normalize_api_base_url(value: str | None, *, default: str, label: str) -> str:
    raw = str(value or "").strip() or default
    if "://" not in raw:
        raw = f"https://{raw.lstrip('/')}"
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError(f"{label} 无效: {value!r}")
    return raw.rstrip("/")


def _create_tempmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return TempMailLolMailbox(proxy=proxy)


def _create_tempmail_web(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return TempMailWebMailbox(
        base_url=extra.get("tempmail_web_base_url", ""),
        proxy=proxy,
    )


def _create_duckmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return DuckMailMailbox(
        api_url=extra.get("duckmail_api_url", ""),
        provider_url=extra.get("duckmail_provider_url", ""),
        bearer=extra.get("duckmail_bearer", ""),
        proxy=proxy,
    )


def _create_ddg_email(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return DDGEmailMailbox(
        bearer=extra.get("ddg_bearer", ""),
        imap_host=extra.get("ddg_imap_host", ""),
        imap_user=extra.get("ddg_imap_user", ""),
        imap_pass=extra.get("ddg_imap_pass", ""),
        proxy=proxy,
    )


def _create_freemail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return FreemailMailbox(
        api_url=extra.get("freemail_api_url", ""),
        admin_token=extra.get("freemail_admin_token", ""),
        username=extra.get("freemail_username", ""),
        password=extra.get("freemail_password", ""),
        proxy=proxy,
    )


def _create_moemail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return MoeMailMailbox(
        api_url=extra.get("moemail_api_url"),
        username=extra.get("moemail_username", ""),
        password=extra.get("moemail_password", ""),
        session_token=extra.get("moemail_session_token", ""),
        proxy=proxy,
    )


def _create_cfworker(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return CFWorkerMailbox(
        api_url=extra.get("cfworker_api_url", ""),
        admin_token=extra.get("cfworker_admin_token", ""),
        domain=extra.get("cfworker_domain", ""),
        fingerprint=extra.get("cfworker_fingerprint", ""),
        proxy=proxy,
    )


def _create_testmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return TestmailMailbox(
        api_url=extra.get("testmail_api_url", ""),
        api_key=extra.get("testmail_api_key", ""),
        namespace=extra.get("testmail_namespace", ""),
        tag_prefix=extra.get("testmail_tag_prefix", ""),
        proxy=proxy,
    )


def _create_local_ms_pool(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from core.local_ms_mailbox import LocalMicrosoftMailboxPool

    return LocalMicrosoftMailboxPool(
        pool_text=extra.get("local_ms_pool_text", ""),
        pool_file=extra.get("local_ms_pool_file", ""),
        state_file=extra.get("local_ms_pool_state_file", ""),
        graph_scope=extra.get("local_ms_graph_scope", ""),
        allow_reuse=str(extra.get("local_ms_pool_allow_reuse", "")).strip().lower() in {"1", "true", "yes", "on"},
        proxy=proxy,
    )


def _create_gptmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return GptMailMailbox(
        api_base=extra.get("gptmail_api_base", ""),
        proxy=proxy,
    )


def _create_laoudo(extra: dict, proxy: str | None) -> 'BaseMailbox':
    return LaoudoMailbox(
        auth_token=extra.get("laoudo_auth", ""),
        email=extra.get("laoudo_email", ""),
        account_id=extra.get("laoudo_account_id", ""),
    )


def _create_generic_http(extra: dict, proxy: str | None, *, pipeline_config: dict | None = None) -> 'BaseMailbox':
    from core.generic_http_mailbox import GenericHttpMailbox
    return GenericHttpMailbox(
        pipeline_config=pipeline_config or {},
        settings=extra,
        proxy=proxy,
    )


def _create_guerrillamail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    api_url = extra.get("guerrillamail_api_url", "")
    return GuerrillaMailbox(proxy=proxy, api_url=api_url)


def _create_mail_tm(extra: dict, proxy: str | None) -> 'BaseMailbox':
    api_url = extra.get("mailtm_api_url", "")
    password = extra.get("mailtm_password", "")
    return MailTmMailbox(proxy=proxy, api_url=api_url, password=password)


def _create_dropmail_me(extra: dict, proxy: str | None) -> 'BaseMailbox':
    api_token = extra.get("dropmail_api_token", "")
    api_url = extra.get("dropmail_api_url", "")
    return DropMailMeMailbox(proxy=proxy, api_token=api_token, api_url=api_url)


def _create_catchmail_io(extra: dict, proxy: str | None) -> 'BaseMailbox':
    api_url = extra.get("catchmail_api_url", "")
    domain = extra.get("catchmail_domain", "")
    return CatchmailIoMailbox(proxy=proxy, api_url=api_url, domain=domain)


def _create_onesecmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.onesecmail import OneSecMailMailbox
    domain = extra.get("onesecmail_domain", "")
    return OneSecMailMailbox(proxy=proxy, domain=domain or None)


def _create_tempmail_so(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.tempmail_so import TempMailSoMailbox
    api_key = extra.get("tempmail_so_api_key", "")
    domain = extra.get("tempmail_so_domain", "")
    return TempMailSoMailbox(proxy=proxy, api_key=api_key or None, domain=domain or None)


def _create_fakemail_net(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.fakemail_net import FakeMailNetMailbox
    return FakeMailNetMailbox(proxy=proxy)


def _create_nada_email(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.nada_email import NadaEmailMailbox
    domain = extra.get("nada_email_domain", "")
    return NadaEmailMailbox(proxy=proxy, domain=domain or None)


def _create_linshigmail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.linshigmail import LinshiGmailMailbox
    service = extra.get("linshigmail_service", "linshigmail")
    domain = extra.get("linshigmail_domain", "")
    return LinshiGmailMailbox(service=service, proxy=proxy, domain=domain or None)


def _create_tempmail_org(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.tempmail_org import TempMailOrgMailbox
    domain = extra.get("tempmail_org_domain", "")
    return TempMailOrgMailbox(proxy=proxy, domain=domain or None)


def _create_guerrilla_mail(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.guerrilla_mail import GuerrillaMailMailbox
    domain = extra.get("guerrilla_mail_domain", "")
    return GuerrillaMailMailbox(proxy=proxy, domain=domain or None)


def _create_mailpoof(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.mailpoof import MailPoofMailbox
    domain = extra.get("mailpoof_domain", "")
    return MailPoofMailbox(proxy=proxy, domain=domain or None)


def _create_tempmail_plus(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.tempmail_plus import TempMailPlusMailbox
    domain = extra.get("tempmail_plus_domain", "")
    return TempMailPlusMailbox(proxy=proxy, domain=domain or None)


def _create_tempmail_io(extra: dict, proxy: str | None) -> 'BaseMailbox':
    from providers.mailbox.tempmail_io import TempMailIoMailbox
    domain = extra.get("tempmail_io_domain", "")
    return TempMailIoMailbox(proxy=proxy, domain=domain or None)


MAILBOX_FACTORY_REGISTRY = {
    "generic_http_mailbox": _create_generic_http,
    "tempmail_lol_api": _create_tempmail,
    "tempmail_web_api": _create_tempmail_web,
    "duckmail_api": _create_duckmail,
    "ddg_email": _create_ddg_email,
    "ddg_email_api": _create_ddg_email,
    "freemail_api": _create_freemail,
    "moemail_api": _create_moemail,
    "cfworker_admin_api": _create_cfworker,
    "testmail_api": _create_testmail,
    "local_ms_pool": _create_local_ms_pool,
    "laoudo_api": _create_laoudo,
    "gptmail_api": _create_gptmail,
    "guerrillamail_api": _create_guerrillamail,
    # backward-compat fallback
    "generic_http": _create_generic_http,
    "tempmail_lol": _create_tempmail,
    "tempmail_web": _create_tempmail_web,
    "duckmail": _create_duckmail,
    "freemail": _create_freemail,
    "moemail": _create_moemail,
    "cfworker": _create_cfworker,
    "testmail": _create_testmail,
    "local_ms": _create_local_ms_pool,
    "laoudo": _create_laoudo,
    "gptmail": _create_gptmail,
    "mailtm_api": _create_mail_tm,
    "mailtm": _create_mail_tm,
    "dropmail_me_api": _create_dropmail_me,
    "dropmail": _create_dropmail_me,
    "catchmail_io_api": _create_catchmail_io,
    "catchmail": _create_catchmail_io,
    "onesecmail_api": _create_onesecmail,
    "onesecmail": _create_onesecmail,
    "tempmail_so_api": _create_tempmail_so,
    "tempmail_so": _create_tempmail_so,
    "fakemail_net_api": _create_fakemail_net,
    "fakemail_net": _create_fakemail_net,
    "nada_email_api": _create_nada_email,
    "nada_email": _create_nada_email,
    "linshigmail_api": _create_linshigmail,
    "linshigmail": _create_linshigmail,
    "tempmail_org_api": _create_tempmail_org,
    "tempmail_org": _create_tempmail_org,
    "guerrilla_mail_api": _create_guerrilla_mail,
    "guerrilla_mail": _create_guerrilla_mail,
    "mailpoof_api": _create_mailpoof,
    "mailpoof": _create_mailpoof,
    "tempmail_plus_api": _create_tempmail_plus,
    "tempmail_plus": _create_tempmail_plus,
    "tempmail_io_api": _create_tempmail_io,
    "tempmail_io": _create_tempmail_io,
}


def create_mailbox(provider: str, extra: dict = None, proxy: str = None) -> 'BaseMailbox':
    """工厂方法：根据 provider 创建对应的 mailbox 实例"""
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from infrastructure.provider_settings_repository import ProviderSettingsRepository

    definitions_repo = ProviderDefinitionsRepository()
    settings_repo = ProviderSettingsRepository()
    provider_key = str(provider or "").strip()
    if not provider_key:
        raise RuntimeError("未选择邮箱 provider，请先在设置页配置并启用默认邮箱 provider")
    definition = definitions_repo.get_by_key("mailbox", provider_key)
    if not definition or not definition.enabled:
        raise RuntimeError(f"邮箱 provider 不存在或未启用: {provider_key}")
    base_extra = dict(extra or {})

    raw_fallbacks = base_extra.get("mail_provider_fallbacks")
    explicit_fallbacks: list[str] = []
    if isinstance(raw_fallbacks, str):
        explicit_fallbacks = [item.strip() for item in raw_fallbacks.split(",") if item.strip()]
    elif isinstance(raw_fallbacks, (list, tuple, set)):
        explicit_fallbacks = [str(item or "").strip() for item in raw_fallbacks if str(item or "").strip()]

    enabled_items = settings_repo.list_enabled("mailbox")
    enabled_keys = [str(item.provider_key or "").strip() for item in enabled_items if str(item.provider_key or "").strip()]
    ordered_keys: list[str] = [provider_key]
    for key in explicit_fallbacks:
        if key not in ordered_keys:
            ordered_keys.append(key)
    for key in enabled_keys:
        if key == provider_key or key == "laoudo" or key in ordered_keys:
            continue
        ordered_keys.append(key)

    providers: list[tuple[str, BaseMailbox]] = []
    for key in ordered_keys:
        current_definition = definitions_repo.get_by_key("mailbox", key)
        if not current_definition or not current_definition.enabled:
            continue
        resolved_extra = settings_repo.resolve_runtime_settings("mailbox", key, base_extra)
        lookup_key = current_definition.driver_type if current_definition else key
        factory = MAILBOX_FACTORY_REGISTRY.get(lookup_key)
        if not factory:
            continue
        try:
            if lookup_key in ("generic_http_mailbox", "generic_http"):
                pipeline_config = current_definition.get_metadata() if current_definition else {}
                providers.append((key, factory(resolved_extra, proxy, pipeline_config=pipeline_config)))
            else:
                providers.append((key, factory(resolved_extra, proxy)))
        except Exception as exc:
            if key == provider_key:
                raise RuntimeError(f"邮箱 provider {key} 初始化失败: {exc}") from exc
            logger.warning("邮箱 provider %s 初始化失败，已跳过: %s", key, exc)

    if not providers:
        raise RuntimeError("没有可用的邮箱 provider 实例")
    if len(providers) == 1:
        return providers[0][1]
    return FallbackMailbox(providers)


class LaoudoMailbox(BaseMailbox):
    """laoudo.com 邮箱服务"""
    def __init__(self, auth_token: str, email: str, account_id: str, api_url: str = ""):
        self.auth = auth_token
        self._email = email
        self._account_id = account_id
        self.api = (api_url or DEFAULT_LAOUDO_API_URL).rstrip("/")
        self._ua = "Mozilla/5.0"

    def get_email(self) -> MailboxAccount:
        return MailboxAccount(
            email=self._email,
            account_id=self._account_id,
            extra={
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "laoudo",
                    "login_identifier": self._email,
                    "display_name": self._email,
                    "credentials": {
                        "authorization": self.auth,
                    },
                    "metadata": {
                        "account_id": self._account_id,
                        "email": self._email,
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "laoudo",
                    "resource_type": "mailbox",
                    "resource_identifier": self._account_id,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "account_id": self._account_id,
                        "email": self._email,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        from curl_cffi import requests as curl_requests
        try:
            r = curl_requests.get(
                f"{self.api}/list",
                params={"accountId": account.account_id, "allReceive": 0,
                        "emailId": 0, "timeSort": 1, "size": 50, "type": 0},
                headers={"authorization": self.auth, "user-agent": self._ua},
                timeout=15, impersonate="chrome131"
            )
            if r.status_code == 200:
                mails = r.json().get("data", {}).get("list", []) or []
                return {m.get("id") or m.get("emailId") for m in mails if m.get("id") or m.get("emailId")}
        except Exception:
            pass
        return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "trae",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        from curl_cffi import requests as curl_requests
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        h = {"authorization": self.auth, "user-agent": self._ua}
        while time.time() - start < timeout:
            try:
                r = curl_requests.get(
                    f"{self.api}/list",
                    params={"accountId": account.account_id, "allReceive": 0,
                            "emailId": 0, "timeSort": 1, "size": 50, "type": 0},
                    headers=h, timeout=15, impersonate="chrome131"
                )
                if r.status_code == 200:
                    mails = r.json().get("data", {}).get("list", []) or []
                    for mail in mails:
                        mid = mail.get("id") or mail.get("emailId")
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        text = (str(mail.get("subject", "")) + " " +
                                str(mail.get("content") or mail.get("html") or ""))
                        if keyword and keyword.lower() not in text.lower():
                            continue
                        m = re.search(code_pattern or r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                        if m:
                            return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(4)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        from curl_cffi import requests as curl_requests
        seen = set(before_ids or [])
        start = time.time()
        headers = {"authorization": self.auth, "user-agent": self._ua}
        while time.time() - start < timeout:
            try:
                r = curl_requests.get(
                    f"{self.api}/list",
                    params={"accountId": account.account_id, "allReceive": 0,
                            "emailId": 0, "timeSort": 1, "size": 50, "type": 0},
                    headers=headers, timeout=15, impersonate="chrome131"
                )
                if r.status_code == 200:
                    mails = r.json().get("data", {}).get("list", []) or []
                    for mail in mails:
                        mid = mail.get("id") or mail.get("emailId")
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        text = (str(mail.get("subject", "")) + " " +
                                str(mail.get("content") or mail.get("html") or ""))
                        link = _extract_verification_link(text, keyword)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(4)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class AitreMailbox(BaseMailbox):
    """mail.aitre.cc 临时邮箱"""
    def __init__(self, email: str, api_url: str = ""):
        self._email = email
        self.api = (api_url or DEFAULT_AITRE_API_URL).rstrip("/")

    def get_email(self) -> MailboxAccount:
        return MailboxAccount(email=self._email)

    def get_current_ids(self, account: MailboxAccount) -> set:
        import requests
        try:
            r = requests.get(f"{self.api}/emails", params={"email": account.email}, timeout=10)
            emails = r.json().get("emails", [])
            return {str(m["id"]) for m in emails if "id" in m}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "trae",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time, requests
        seen = set(before_ids) if before_ids else set()
        last_check = None
        start = time.time()
        while time.time() - start < timeout:
            params = {"email": account.email}
            if last_check:
                params["lastCheck"] = last_check
            try:
                r = requests.get(f"{self.api}/poll", params=params, timeout=10)
                data = r.json()
                last_check = data.get("lastChecked")
                if data.get("count", 0) > 0:
                    r2 = requests.get(f"{self.api}/emails", params={"email": account.email}, timeout=10)
                    for mail in r2.json().get("emails", []):
                        mid = str(mail.get("id", ""))
                        if mid in seen:
                            continue
                        seen.add(mid)
                        text = mail.get("preview", "") + mail.get("content", "")
                        if keyword and keyword.lower() not in text.lower():
                            continue
                        m = re.search(code_pattern or r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                        if m:
                            return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time, requests
        seen = set(before_ids or [])
        last_check = None
        start = time.time()
        while time.time() - start < timeout:
            params = {"email": account.email}
            if last_check:
                params["lastCheck"] = last_check
            try:
                r = requests.get(f"{self.api}/poll", params=params, timeout=10)
                data = r.json()
                last_check = data.get("lastChecked")
                if data.get("count", 0) > 0:
                    r2 = requests.get(f"{self.api}/emails", params={"email": account.email}, timeout=10)
                    for mail in r2.json().get("emails", []):
                        mid = str(mail.get("id", ""))
                        if mid in seen:
                            continue
                        seen.add(mid)
                        text = str(mail.get("preview", "")) + " " + str(mail.get("content", ""))
                        link = _extract_verification_link(text, keyword)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class TempMailLolMailbox(BaseMailbox):
    """tempmail.lol 免费临时邮箱（无需注册，自动生成）"""

    def __init__(self, proxy: str = None, api_url: str = ""):
        self.api = (api_url or DEFAULT_TEMPMAIL_LOL_API_URL).rstrip("/")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._token = None
        self._email = None

    def get_email(self) -> MailboxAccount:
        import requests
        r = requests.post(f"{self.api}/inbox/create",
            json={},
            proxies=self.proxy, timeout=15)
        data = r.json()
        self._email = data.get("address") or data.get("email", "")
        self._token = data.get("token", "")
        return MailboxAccount(
            email=self._email,
            account_id=self._token,
            extra={
                "mailbox_provider_key": "tempmail_lol_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "tempmail_lol",
                    "resource_type": "mailbox",
                    "resource_identifier": self._token,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "token": self._token,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        import requests
        try:
            r = requests.get(f"{self.api}/inbox",
                params={"token": account.account_id},
                proxies=self.proxy, timeout=10)
            return {str(m["id"]) for m in r.json().get("emails", [])}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time, requests
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = requests.get(f"{self.api}/inbox",
                    params={"token": account.account_id},
                    proxies=self.proxy, timeout=10)
                for mail in sorted(r.json().get("emails", []), key=lambda x: x.get("date", 0), reverse=True):
                    mid = str(mail.get("id", ""))
                    if mid in seen:
                        continue
                    seen.add(mid)
                    text = mail.get("subject", "") + " " + mail.get("body", "") + " " + mail.get("html", "")
                    if keyword and keyword.lower() not in text.lower():
                        continue

                    # 使用 grok-register-main 的灵活验证码提取策略
                    code = self._extract_verification_code_grok(text)
                    if code:
                        return code
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time, requests
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = requests.get(f"{self.api}/inbox",
                    params={"token": account.account_id},
                    proxies=self.proxy, timeout=10)
                for mail in sorted(r.json().get("emails", []), key=lambda x: x.get("date", 0), reverse=True):
                    mid = str(mail.get("id", ""))
                    if mid in seen:
                        continue
                    seen.add(mid)
                    text = str(mail.get("subject", "")) + " " + str(mail.get("body", "")) + " " + str(mail.get("html", ""))
                    link = _extract_verification_link(text, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class TempMailWebMailbox(BaseMailbox):
    """参考项目同款 Temp-Mail Web API。"""

    def __init__(self, base_url: str = "", proxy: str = None):
        self.base_url = _normalize_api_base_url(
            base_url,
            default=DEFAULT_TEMPMAIL_WEB_BASE_URL,
            label="Temp-Mail Web URL",
        )
        self.proxy = str(proxy or "").strip()
        self._accounts: dict[str, str] = {}
        self._executor = None
        self._browser = None
        self._page = None

    def _ensure_browser(self):
        if self._page is not None:
            return self._page
        from camoufox.sync_api import Camoufox

        launch_opts = {"headless": True}
        if self.proxy:
            parsed = urlparse(self.proxy)
            if parsed.scheme and parsed.hostname and parsed.port:
                proxy_config = {"server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"}
                if parsed.username:
                    proxy_config["username"] = parsed.username
                if parsed.password:
                    proxy_config["password"] = parsed.password
                launch_opts["proxy"] = proxy_config
            else:
                launch_opts["proxy"] = {"server": self.proxy}
            launch_opts["geoip"] = True
        self._browser = Camoufox(**launch_opts)
        browser = self._browser.__enter__()
        self._page = browser.new_page()
        self._page.goto(self.base_url, wait_until="domcontentloaded", timeout=30000)
        return self._page

    def _run_in_browser_thread(self, fn):
        from concurrent.futures import ThreadPoolExecutor

        if self._executor is None:
            self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tempmail-web")
        future = self._executor.submit(fn)
        return future.result()

    @staticmethod
    def _decode_json_response(response: dict, action: str):
        import json

        status = int((response or {}).get("status", 0) or 0)
        text = str((response or {}).get("body", "") or "")
        if status != 200:
            raise RuntimeError(
                f"Temp-Mail Web {action} 失败: HTTP {status} {text[:300]}"
            )
        try:
            return json.loads(text)
        except Exception as exc:
            raise RuntimeError(
                f"Temp-Mail Web {action} 返回非 JSON: {exc}; body={text[:300]}"
            ) from exc

    def _request_json(self, method: str, path: str, *, auth_header: str = "") -> dict | list:
        import random
        import time

        target_url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        action = "创建邮箱" if path.lstrip("/") == "mailbox" else "拉取消息"
        max_attempts = 4 if path.lstrip("/") == "mailbox" else 2

        for attempt in range(1, max_attempts + 1):
            def _browser_call():
                page = self._ensure_browser()
                return page.evaluate(
                    """
                    async ({ targetUrl, method, authHeader, baseUrl }) => {
                      try {
                        const response = await fetch(targetUrl, {
                          method,
                          credentials: 'include',
                          referrer: baseUrl,
                          headers: {
                            'Accept': 'application/json',
                            ...(method === 'GET' ? { 'Cache-Control': 'no-cache' } : {}),
                            ...(authHeader ? { 'Authorization': authHeader } : {}),
                          },
                          ...(method === 'POST' ? { body: '{}' } : {}),
                        });
                        return {
                          status: response.status,
                          body: await response.text(),
                        };
                      } catch (error) {
                        return {
                          status: 0,
                          body: error instanceof Error ? error.message : String(error),
                        };
                      }
                    }
                    """,
                    {
                        "targetUrl": target_url,
                        "method": method,
                        "authHeader": auth_header,
                        "baseUrl": self.base_url,
                    },
                )

            result = self._run_in_browser_thread(_browser_call)
            status = int((result or {}).get("status", 0) or 0)
            if status != 429 or attempt >= max_attempts:
                return self._decode_json_response(result, action)
            wait_seconds = min(20, 3 * attempt + random.uniform(0.5, 2.5))
            print(f"[TempMailWeb] {action} 遇到 429，等待 {wait_seconds:.1f}s 后重试 ({attempt}/{max_attempts})")
            time.sleep(wait_seconds)

        return self._decode_json_response(result, action)

    def get_email(self) -> MailboxAccount:
        import json

        data = self._request_json("POST", "/mailbox")
        address = str(data.get("address") or data.get("mailbox") or data.get("email") or "").strip()
        token = str(data.get("token") or "").strip()
        if not address or not token:
            raise RuntimeError(f"Temp-Mail Web 创建邮箱失败: {json.dumps(data, ensure_ascii=False)[:300]}")
        self._accounts[address] = token
        print(f"[TempMailWeb] 生成邮箱: {address}")
        return MailboxAccount(
            email=address,
            account_id=token,
            extra={
                "mailbox_provider_key": "tempmail_web_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "tempmail_web",
                    "resource_type": "mailbox",
                    "resource_identifier": token,
                    "handle": address,
                    "display_name": address,
                    "metadata": {
                        "email": address,
                        "token": token,
                        "base_url": self.base_url,
                    },
                },
            },
        )

    def _fetch_messages(self, account: MailboxAccount) -> list[dict]:
        token = str(account.account_id or self._accounts.get(account.email) or "").strip()
        if not token:
            raise RuntimeError(f"Temp-Mail Web 缺少 token: {account.email}")
        data = self._request_json("GET", "/messages", auth_header=f"Bearer {token}")
        if isinstance(data, dict) and isinstance(data.get("messages"), list):
            return list(data.get("messages") or [])
        if isinstance(data, list):
            return data
        return []

    @staticmethod
    def _message_id(message: dict) -> str:
        return str(
            message.get("id")
            or message.get("_id")
            or f"{message.get('createdAt', '')}:{message.get('subject', '')}"
        )

    @staticmethod
    def _extract_code(message: dict, code_pattern: str | None = None) -> str:
        subject = str(message.get("subject") or "").strip()
        if subject:
            last_token = subject.split()[-1]
            if re.fullmatch(r"\d{6}", last_token):
                return last_token
        text = " ".join(
            str(message.get(key) or "")
            for key in ("subject", "body", "text", "content", "html")
        )
        match = re.search(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)", text)
        if not match:
            return ""
        return match.group(1) if match.groups() else match.group(0)

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            return {
                self._message_id(item)
                for item in self._fetch_messages(account)
                if self._message_id(item)
            }
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import time

        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                messages = self._fetch_messages(account)
                for item in messages:
                    mid = self._message_id(item)
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    text = " ".join(
                        str(item.get(key) or "")
                        for key in ("subject", "body", "text", "content", "html")
                    )
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    code = self._extract_code(item, code_pattern=code_pattern)
                    if code:
                        print(f"[TempMailWeb] 收到验证码: {code}")
                        return code
            except Exception:
                pass
            time.sleep(5)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time

        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                messages = self._fetch_messages(account)
                for item in messages:
                    mid = self._message_id(item)
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    text = " ".join(
                        str(item.get(key) or "")
                        for key in ("subject", "body", "text", "content", "html")
                    )
                    link = _extract_verification_link(text, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(5)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")

    def __del__(self):
        executor = getattr(self, "_executor", None)
        browser = getattr(self, "_browser", None)
        if executor is not None and browser is not None:
            try:
                executor.submit(browser.__exit__, None, None, None).result(timeout=5)
            except Exception:
                pass
        if executor is not None:
            try:
                executor.shutdown(wait=False, cancel_futures=False)
            except Exception:
                pass


class DuckMailMailbox(BaseMailbox):
    """DuckMail 自动生成邮箱（随机创建账号）"""

    def __init__(self, api_url: str = "",
                 provider_url: str = "",
                 bearer: str = "",
                 proxy: str = None):
        self.api = api_url.rstrip("/")
        self.provider_url = provider_url
        self.bearer = bearer
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._token = None
        self._address = None

    def _common_headers(self) -> dict:
        return {
            "authorization": f"Bearer {self.bearer}",
            "content-type": "application/json",
            "x-api-provider-base-url": self.provider_url,
        }

    def get_email(self) -> MailboxAccount:
        import requests, random, string
        username = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
        password = "Test" + "".join(random.choices(string.digits, k=8)) + "!"
        domain = self.provider_url.replace("https://api.", "").replace("https://", "")
        address = f"{username}@{domain}"
        # 创建账号
        r = insecure_request(requests.post, f"{self.api}/api/mail?endpoint=%2Faccounts",
            json={"address": address, "password": password},
            headers=self._common_headers(), proxies=self.proxy, timeout=15)
        data = r.json()
        self._address = data.get("address", address)
        # 登录获取 token
        r2 = insecure_request(requests.post, f"{self.api}/api/mail?endpoint=%2Ftoken",
            json={"address": self._address, "password": password},
            headers=self._common_headers(), proxies=self.proxy, timeout=15)
        self._token = r2.json().get("token", "")
        return MailboxAccount(
            email=self._address,
            account_id=self._token,
            extra={
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "duckmail",
                    "login_identifier": self._address,
                    "display_name": self._address,
                    "credentials": {
                        "address": self._address,
                        "password": password,
                        "token": self._token,
                    },
                    "metadata": {
                        "provider_url": self.provider_url,
                        "api_url": self.api,
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "duckmail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._token,
                    "handle": self._address,
                    "display_name": self._address,
                    "metadata": {
                        "email": self._address,
                        "provider_url": self.provider_url,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        import requests
        try:
            r = insecure_request(requests.get, f"{self.api}/api/mail?endpoint=%2Fmessages%3Fpage%3D1",
                headers={"authorization": f"Bearer {account.account_id}",
                         "x-api-provider-base-url": self.provider_url},
                proxies=self.proxy, timeout=10)
            return {str(m["id"]) for m in r.json().get("hydra:member", [])}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time, requests
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = insecure_request(requests.get, f"{self.api}/api/mail?endpoint=%2Fmessages%3Fpage%3D1",
                    headers={"authorization": f"Bearer {account.account_id}",
                             "x-api-provider-base-url": self.provider_url},
                    proxies=self.proxy, timeout=10)
                msgs = r.json().get("hydra:member", [])
                for msg in msgs:
                    mid = str(msg.get("id") or msg.get("msgid") or "")
                    if mid in seen: continue
                    seen.add(mid)
                    # 请求邮件详情获取完整 text
                    try:
                        r2 = insecure_request(requests.get, f"{self.api}/api/mail?endpoint=%2Fmessages%2F{mid}",
                            headers={"authorization": f"Bearer {account.account_id}",
                                     "x-api-provider-base-url": self.provider_url},
                            proxies=self.proxy, timeout=10)
                        detail = r2.json()
                        body = str(detail.get("text") or "") + " " + str(detail.get("subject") or "")
                    except Exception:
                        body = str(msg.get("subject") or "")
                    body = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '', body)
                    m = re.search(r"(?<!#)(?<!\d)(\d{6})(?!\d)", body)
                    if m: return m.group(1)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time, requests
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = insecure_request(requests.get, f"{self.api}/api/mail?endpoint=%2Fmessages%3Fpage%3D1",
                    headers={"authorization": f"Bearer {account.account_id}",
                             "x-api-provider-base-url": self.provider_url},
                    proxies=self.proxy, timeout=10)
                msgs = r.json().get("hydra:member", [])
                for msg in msgs:
                    mid = str(msg.get("id") or msg.get("msgid") or "")
                    if mid in seen:
                        continue
                    seen.add(mid)
                    try:
                        r2 = insecure_request(requests.get, f"{self.api}/api/mail?endpoint=%2Fmessages%2F{mid}",
                            headers={"authorization": f"Bearer {account.account_id}",
                                     "x-api-provider-base-url": self.provider_url},
                            proxies=self.proxy, timeout=10)
                        detail = r2.json()
                        body = str(detail.get("text") or "") + " " + str(detail.get("html") or "") + " " + str(detail.get("subject") or "")
                    except Exception:
                        body = str(msg.get("subject") or "")
                    link = _extract_verification_link(body, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class CFWorkerMailbox(BaseMailbox):
    """Cloudflare Worker 自建临时邮箱服务"""

    def __init__(self, api_url: str, admin_token: str = "", domain: str = "",
                 fingerprint: str = "", proxy: str = None):
        self.api = api_url.rstrip("/")
        self.admin_token = admin_token
        self.domain = domain
        self.fingerprint = fingerprint
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._token = None

    def _headers(self) -> dict:
        h = {
            "accept": "application/json, text/plain, */*",
            "content-type": "application/json",
            "x-admin-auth": self.admin_token,
        }
        if self.fingerprint:
            h["x-fingerprint"] = self.fingerprint
        return h

    def get_email(self) -> MailboxAccount:
        import requests, random, string
        name = "".join(random.choices(string.ascii_lowercase + string.digits, k=10))
        payload = {"enablePrefix": True, "name": name}
        if self.domain:
            payload["domain"] = self.domain
        r = requests.post(f"{self.api}/admin/new_address",
            json=payload, headers=self._headers(),
            proxies=self.proxy, timeout=15)
        print(f"[CFWorker] new_address status={r.status_code} resp={r.text[:200]}")
        data = r.json()
        email = data.get("email", data.get("address", ""))
        token = data.get("token", data.get("jwt", ""))
        self._token = token
        print(f"[CFWorker] 生成邮箱: {email} token={token[:40] if token else 'NONE'}...")
        return MailboxAccount(
            email=email,
            account_id=token,
            extra={
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "cfworker",
                    "resource_type": "mailbox",
                    "resource_identifier": token or email,
                    "handle": email,
                    "display_name": email,
                    "metadata": {
                        "email": email,
                        "token": token,
                        "api_url": self.api,
                        "domain": self.domain,
                    },
                },
            },
        )

    def _get_mails(self, email: str) -> list:
        import requests
        r = requests.get(f"{self.api}/admin/mails",
            params={"limit": 20, "offset": 0, "address": email},
            headers=self._headers(), proxies=self.proxy, timeout=10)
        data = r.json()
        return data.get("results", data) if isinstance(data, dict) else data

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            mails = self._get_mails(account.email)
            return {str(m.get("id", "")) for m in mails}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                mails = self._get_mails(account.email)
                for mail in sorted(mails, key=lambda x: x.get("id", 0), reverse=True):
                    mid = str(mail.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    raw = str(mail.get("raw", ""))
                    # 1. 优先匹配 <span>XXXXXX</span> （Trae 邮件格式）
                    code_m = re.search(r'<span[^>]*>\s*(\d{6})\s*</span>', raw)
                    if code_m:
                        return code_m.group(1)
                    # 2. 跳过 MIME header，只搜 body 部分，避免匹配时间戳
                    body_start = raw.find('\r\n\r\n')
                    search_text = raw[body_start:] if body_start != -1 else raw
                    search_text = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '', search_text)
                    # 排除时间戳模式 m=+XXXXXX. 和 t=XXXXXXXXXX
                    search_text = re.sub(r'm=\+\d+\.\d+', '', search_text)
                    search_text = re.sub(r'\bt=\d+\b', '', search_text)
                    m = re.search(code_pattern or r'(?<!#)(?<!\d)(\d{6})(?!\d)', search_text)
                    if m:
                        return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                mails = self._get_mails(account.email)
                for mail in sorted(mails, key=lambda x: x.get("id", 0), reverse=True):
                    mid = str(mail.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    raw = str(mail.get("raw", ""))
                    link = _extract_verification_link(raw, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class MoeMailMailbox(BaseMailbox):
    """MoeMail (sall.cc) 邮箱服务 - 自动注册账号并生成临时邮箱"""

    def __init__(
        self,
        api_url: str = "",
        username: str = "",
        password: str = "",
        session_token: str = "",
        proxy: str = None,
    ):
        self.api = _normalize_api_base_url(api_url, default="", label="MoeMail API URL")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._configured_username = str(username or "").strip()
        self._configured_password = str(password or "")
        self._configured_session_token = str(session_token or "").strip()
        self._session_token = self._configured_session_token or None
        self._email = None
        self._session = None
        self._username = self._configured_username
        self._password = self._configured_password

    def _new_session(self):
        s = _create_high_concurrency_session(self.proxy)
        ua = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        s.headers.update({"user-agent": ua, "origin": self.api, "referer": f"{self.api}/zh-CN/login"})
        return s

    def _extract_session_token(self, session) -> str:
        for cookie in session.cookies:
            if "session-token" in cookie.name:
                return cookie.value
        return ""

    def _apply_session_token(self, session, token: str) -> None:
        domain = urlparse(self.api).hostname or ""
        cookie_names = [
            "__Secure-authjs.session-token",
            "authjs.session-token",
            "__Secure-next-auth.session-token",
            "next-auth.session-token",
        ]
        for name in cookie_names:
            session.cookies.set(name, token, domain=domain, path="/")
            session.cookies.set(name, token, path="/")

    def _login_with_existing_account(self) -> str:
        s = self._new_session()

        if self._configured_session_token:
            self._apply_session_token(s, self._configured_session_token)
            self._session = s
            self._session_token = self._configured_session_token
            print("[MoeMail] 使用已提供的 session-token")
            return self._configured_session_token

        if not (self._configured_username and self._configured_password):
            raise RuntimeError("MoeMail 未配置可复用账号，请提供用户名密码或 session-token")

        with suppress_insecure_request_warning():
            csrf_r = s.get(f"{self.api}/api/auth/csrf", timeout=10)
        csrf = csrf_r.json().get("csrfToken", "")
        with suppress_insecure_request_warning():
            login_resp = s.post(
                f"{self.api}/api/auth/callback/credentials",
                headers={"content-type": "application/x-www-form-urlencoded"},
                data=urlencode({
                    "username": self._configured_username,
                    "password": self._configured_password,
                    "csrfToken": csrf,
                    "redirect": "false",
                    "callbackUrl": self.api,
                }),
                allow_redirects=True,
                timeout=15,
            )
        self._session = s
        self._username = self._configured_username
        self._password = self._configured_password
        token = self._extract_session_token(s)
        if token:
            self._session_token = token
            print("[MoeMail] 使用手动注册账号登录成功")
            return token
        raise RuntimeError(
            f"MoeMail 登录失败: 已提供用户名密码，但未获取到 session-token (HTTP {login_resp.status_code})"
        )

    def _ensure_session(self) -> str:
        if self._session_token and self._session is not None:
            return self._session_token
        if self._configured_session_token or self._configured_username:
            return self._login_with_existing_account()
        return self._register_and_login()

    def _register_and_login(self) -> str:
        import random, string

        s = self._new_session()
        # 注册
        username = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        password = "Test" + "".join(random.choices(string.digits, k=8)) + "!"
        self._username = username
        self._password = password
        print(f"[MoeMail] 注册账号: {username} / {password}")
        with suppress_insecure_request_warning():
            r_reg = s.post(f"{self.api}/api/auth/register",
                json={"username": username, "password": password, "turnstileToken": ""},
                timeout=15)
        print(f"[MoeMail] 注册结果: {r_reg.status_code} {r_reg.text[:80]}")
        if r_reg.status_code >= 400:
            try:
                register_error = r_reg.json().get("error") or r_reg.text
            except Exception:
                register_error = r_reg.text
            raise RuntimeError(f"MoeMail 注册失败: {str(register_error).strip() or f'HTTP {r_reg.status_code}'}")
        # 获取 CSRF
        with suppress_insecure_request_warning():
            csrf_r = s.get(f"{self.api}/api/auth/csrf", timeout=10)
        csrf = csrf_r.json().get("csrfToken", "")
        # 登录
        with suppress_insecure_request_warning():
            login_resp = s.post(f"{self.api}/api/auth/callback/credentials",
                headers={"content-type": "application/x-www-form-urlencoded"},
                data=urlencode({
                    "username": username,
                    "password": password,
                    "csrfToken": csrf,
                    "redirect": "false",
                    "callbackUrl": self.api,
                }),
                allow_redirects=True, timeout=15)
        self._session = s
        token = self._extract_session_token(s)
        if token:
            self._session_token = token
            print(f"[MoeMail] 登录成功")
            return token
        print(f"[MoeMail] 登录失败，cookies: {[c.name for c in s.cookies]}")
        raise RuntimeError(
            f"MoeMail 登录失败: 未获取到 session-token (HTTP {login_resp.status_code})"
        )

    # 优先用这些域名（信誉较好，不易被 AWS/Google 等拒绝）
    _PREFERRED_DOMAINS = ("sall.cc", "cnmlgb.de", "zhooo.org", "coolkid.icu")

    def get_email(self) -> MailboxAccount:
        self._session_token = self._configured_session_token or None
        self._session = None
        self._ensure_session()
        import random, string
        name = "".join(random.choices(string.ascii_letters + string.digits, k=8))
        # 获取可用域名列表，优先选信誉好的域名，避免被 AWS 等平台拒绝
        domain = "sall.cc"
        try:
            with suppress_insecure_request_warning():
                cfg_r = self._session.get(f"{self.api}/api/config", timeout=10)
            all_domains = [d.strip() for d in cfg_r.json().get("emailDomains", "sall.cc").split(",") if d.strip()]
            if all_domains:
                # 从可用域名中筛选优先域名，按 _PREFERRED_DOMAINS 顺序选择
                preferred = [d for d in self._PREFERRED_DOMAINS if d in all_domains]
                if preferred:
                    domain = random.choice(preferred)
                else:
                    # 无优先域名可用，从剩余中随机选
                    domain = random.choice(all_domains)
        except Exception:
            pass
        with suppress_insecure_request_warning():
            r = self._session.post(f"{self.api}/api/emails/generate",
                json={"name": name, "domain": domain, "expiryTime": 86400000},
                timeout=15)
        data = r.json()
        self._email = data.get("email", data.get("address", ""))
        email_id = data.get("id", "")
        print(f"[MoeMail] 生成邮箱: {self._email} id={email_id} domain={domain} status={r.status_code}")
        if not email_id:
            print(f"[MoeMail] 生成失败: {data}")
            generate_error = data.get("error") or data.get("message") or r.text
            raise RuntimeError(f"MoeMail 生成邮箱失败: {str(generate_error).strip() or f'HTTP {r.status_code}'}")
        if not self._email:
            raise RuntimeError("MoeMail 生成邮箱失败: 返回结果缺少 email")
        self._email_count = getattr(self, '_email_count', 0) + 1
        return MailboxAccount(
            email=self._email,
            account_id=str(email_id),
            extra={
                "mailbox_provider_key": "moemail_api",
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "moemail",
                    "login_identifier": getattr(self, "_username", ""),
                    "display_name": getattr(self, "_username", "") or self._email,
                    "credentials": {
                        "username": getattr(self, "_username", ""),
                        "password": getattr(self, "_password", ""),
                        "session_token": self._session_token,
                    },
                    "metadata": {
                        "api_url": self.api,
                        "email": self._email,
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "moemail",
                    "resource_type": "mailbox",
                    "resource_identifier": str(email_id),
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "api_url": self.api,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            with suppress_insecure_request_warning():
                r = self._session.get(f"{self.api}/api/emails/{account.account_id}", timeout=10)
            return {str(m.get("id", "")) for m in r.json().get("messages", [])}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None,
                      code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        pattern = re.compile(code_pattern) if code_pattern else None
        while time.time() - start < timeout:
            try:
                with suppress_insecure_request_warning():
                    r = self._session.get(f"{self.api}/api/emails/{account.account_id}",
                        timeout=10)
                msgs = r.json().get("messages", [])
                for msg in msgs:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen: continue
                    seen.add(mid)
                    body = str(msg.get("content") or msg.get("text") or msg.get("body") or msg.get("html") or "") + " " + str(msg.get("subject") or "")
                    body = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '', body)
                    if pattern:
                        m = pattern.search(body)
                    else:
                        m = re.search(code_pattern or r'(?<!#)(?<!\d)(\d{6})(?!\d)', body)
                    if m: return m.group(1) if m.groups() else m.group(0) if code_pattern else m.group(1)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                with suppress_insecure_request_warning():
                    r = self._session.get(f"{self.api}/api/emails/{account.account_id}",
                        timeout=10)
                msgs = r.json().get("messages", [])
                for msg in msgs:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    body = (
                        str(msg.get("content") or "") + " " +
                        str(msg.get("text") or "") + " " +
                        str(msg.get("body") or "") + " " +
                        str(msg.get("html") or "") + " " +
                        str(msg.get("subject") or "")
                    )
                    link = _extract_verification_link(body, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class FreemailMailbox(BaseMailbox):
    """
    Freemail 自建邮箱服务（基于 Cloudflare Worker）
    项目: https://github.com/idinging/freemail
    支持管理员令牌或账号密码两种认证方式
    """

    def __init__(self, api_url: str, admin_token: str = "",
                 username: str = "", password: str = "",
                 proxy: str = None):
        self.api = api_url.rstrip("/")
        self.admin_token = admin_token
        self.username = username
        self.password = password
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = None
        self._email = None

    def _get_session(self):
        import requests
        s = requests.Session()
        s.proxies = self.proxy
        if self.admin_token:
            s.headers.update({"Authorization": f"Bearer {self.admin_token}"})
        elif self.username and self.password:
            s.post(f"{self.api}/api/login",
                json={"username": self.username, "password": self.password},
                timeout=15)
        self._session = s
        return s

    def get_email(self) -> MailboxAccount:
        if not self._session:
            self._get_session()
        import requests
        r = self._session.get(f"{self.api}/api/generate", timeout=15)
        data = r.json()
        email = data.get("email", "")
        self._email = email
        print(f"[Freemail] 生成邮箱: {email}")
        provider_account = {
            "provider_type": "mailbox",
            "provider_name": "freemail",
            "login_identifier": self.username or email,
            "display_name": self.username or email,
            "credentials": {},
            "metadata": {
                "api_url": self.api,
                "auth_mode": "admin_token" if self.admin_token else "username_password",
            },
        }
        if self.admin_token:
            provider_account["credentials"]["admin_token"] = self.admin_token
        if self.username:
            provider_account["credentials"]["username"] = self.username
        if self.password:
            provider_account["credentials"]["password"] = self.password
        return MailboxAccount(
            email=email,
            account_id=email,
            extra={
                "provider_account": provider_account,
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "freemail",
                    "resource_type": "mailbox",
                    "resource_identifier": email,
                    "handle": email,
                    "display_name": email,
                    "metadata": {
                        "email": email,
                        "api_url": self.api,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            r = self._session.get(f"{self.api}/api/emails",
                params={"mailbox": account.email, "limit": 50}, timeout=10)
            return {str(m["id"]) for m in r.json() if "id" in m}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = self._session.get(f"{self.api}/api/emails",
                    params={"mailbox": account.email, "limit": 20}, timeout=10)
                for msg in r.json():
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen: continue
                    seen.add(mid)
                    # 直接用 verification_code 字段
                    code = str(msg.get("verification_code") or "")
                    if code and code != "None":
                        return code
                    # 兜底：从 preview 提取
                    text = str(msg.get("preview", "")) + " " + str(msg.get("subject", ""))
                    m = re.search(r"(?<!\d)(\d{6})(?!\d)", text)
                    if m: return m.group(1)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = self._session.get(f"{self.api}/api/emails",
                    params={"mailbox": account.email, "limit": 20}, timeout=10)
                for msg in r.json():
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    text = " ".join(
                        str(msg.get(key, ""))
                        for key in ("preview", "subject", "html", "text", "content", "body")
                    )
                    link = _extract_verification_link(text, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class TestmailMailbox(BaseMailbox):
    """testmail.app 邮箱服务，地址格式为 {namespace}.{tag}@inbox.testmail.app。"""

    def __init__(
        self,
        api_url: str = "",
        api_key: str = "",
        namespace: str = "",
        tag_prefix: str = "",
        proxy: str = None,
    ):
        self.api = _normalize_api_base_url(api_url, default="", label="Testmail API URL")
        self.api_key = str(api_key or "").strip()
        self.namespace = str(namespace or "").strip()
        self.tag_prefix = str(tag_prefix or "").strip().strip(".")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None

    def _assert_ready(self) -> None:
        if not self.api_key:
            raise RuntimeError("Testmail 未配置 API Key")
        if not self.namespace:
            raise RuntimeError("Testmail 未配置 namespace")

    def _build_tag(self) -> str:
        import random
        import string

        suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        return f"{self.tag_prefix}.{suffix}" if self.tag_prefix else suffix

    def _query_inbox(
        self,
        *,
        tag: str,
        timestamp_from: int | None,
        livequery: bool = False,
        limit: int = 20,
    ) -> list[dict]:
        import requests

        params = {
            "apikey": self.api_key,
            "namespace": self.namespace,
            "tag": tag,
            "limit": limit,
        }
        if timestamp_from is not None:
            params["timestamp_from"] = int(timestamp_from)
        if livequery:
            params["livequery"] = "true"
        response = requests.get(self.api, params=params, proxies=self.proxy, timeout=15)
        payload = response.json()
        if payload.get("result") == "fail":
            raise RuntimeError(f"Testmail 查询失败: {payload.get('message') or response.text}")
        return payload.get("emails", []) or []

    @staticmethod
    def _message_id(mail: dict) -> str:
        return str(
            mail.get("id")
            or mail.get("message_id")
            or f"{mail.get('timestamp', '')}:{mail.get('tag', '')}:{mail.get('subject', '')}"
        )

    @staticmethod
    def _message_text(mail: dict) -> str:
        return " ".join(
            str(mail.get(key, "") or "")
            for key in ("subject", "text", "html")
        )

    def get_email(self) -> MailboxAccount:
        import time

        self._assert_ready()
        tag = self._build_tag()
        email = f"{self.namespace}.{tag}@inbox.testmail.app"
        created_at_ms = int(time.time() * 1000)
        return MailboxAccount(
            email=email,
            account_id=tag,
            extra={
                "provider_account": {
                    "provider_type": "mailbox",
                    "provider_name": "testmail",
                    "login_identifier": self.namespace,
                    "display_name": self.namespace,
                    "credentials": {
                        "api_key": self.api_key,
                    },
                    "metadata": {
                        "api_url": self.api,
                        "namespace": self.namespace,
                        "tag_prefix": self.tag_prefix,
                    },
                },
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "testmail",
                    "resource_type": "mailbox",
                    "resource_identifier": email,
                    "handle": email,
                    "display_name": email,
                    "metadata": {
                        "email": email,
                        "namespace": self.namespace,
                        "tag": tag,
                        "api_url": self.api,
                        "created_at_ms": created_at_ms,
                    },
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        tag = str(account.account_id or "")
        if not tag:
            return set()
        started = ((account.extra or {}).get("provider_resource") or {}).get("metadata", {}).get("created_at_ms")
        try:
            mails = self._query_inbox(tag=tag, timestamp_from=started, limit=20)
            return {self._message_id(mail) for mail in mails if self._message_id(mail)}
        except Exception:
            return set()

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re
        import time

        tag = str(account.account_id or "")
        if not tag:
            raise RuntimeError("Testmail mailbox 缺少 tag")
        seen = set(before_ids or [])
        started = ((account.extra or {}).get("provider_resource") or {}).get("metadata", {}).get("created_at_ms")
        pattern = re.compile(code_pattern) if code_pattern else None
        start = time.time()
        while time.time() - start < timeout:
            try:
                mails = self._query_inbox(tag=tag, timestamp_from=started, limit=20)
                for mail in sorted(mails, key=lambda item: item.get("timestamp", 0), reverse=True):
                    mid = self._message_id(mail)
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    text = self._message_text(mail)
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    text = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '', text)
                    match = pattern.search(text) if pattern else re.search(r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                    if match:
                        return match.group(1) if match.groups() else match.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time

        tag = str(account.account_id or "")
        if not tag:
            raise RuntimeError("Testmail mailbox 缺少 tag")
        seen = set(before_ids or [])
        started = ((account.extra or {}).get("provider_resource") or {}).get("metadata", {}).get("created_at_ms")
        start = time.time()
        while time.time() - start < timeout:
            try:
                mails = self._query_inbox(tag=tag, timestamp_from=started, limit=20)
                for mail in sorted(mails, key=lambda item: item.get("timestamp", 0), reverse=True):
                    mid = self._message_id(mail)
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    link = _extract_verification_link(self._message_text(mail), keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"等待验证链接超时 ({timeout}s)")


class DDGEmailMailbox(BaseMailbox):
    """DuckDuckGo Email Protection — 生成 @duck.com 私密别名，通过 IMAP 从转发邮箱读取验证码"""

    DDG_API = "https://quack.duckduckgo.com/api/email/addresses"

    # 常见邮箱 IMAP 地址自动匹配
    _IMAP_HOSTS = {
        "163.com": "imap.163.com",
        "126.com": "imap.126.com",
        "qq.com": "imap.qq.com",
        "gmail.com": "imap.gmail.com",
        "outlook.com": "imap-mail.outlook.com",
        "hotmail.com": "imap-mail.outlook.com",
        "yahoo.com": "imap.mail.yahoo.com",
    }

    def __init__(self, bearer: str = "", imap_host: str = "",
                 imap_user: str = "", imap_pass: str = "", proxy: str = None):
        self.bearer = bearer
        self.imap_host = imap_host
        self.imap_user = imap_user
        self.imap_pass = imap_pass
        self.proxy = {"http": proxy, "https": proxy} if proxy else None

        # 自动推断 IMAP host
        if not self.imap_host and self.imap_user and "@" in self.imap_user:
            domain = self.imap_user.split("@", 1)[1].lower()
            self.imap_host = self._IMAP_HOSTS.get(domain, f"imap.{domain}")

    def _headers(self) -> dict:
        return {
            "authorization": f"Bearer {self.bearer}",
            "origin": "https://duckduckgo.com",
            "referer": "https://duckduckgo.com/",
        }

    def get_email(self) -> MailboxAccount:
        import requests
        r = insecure_request(
            requests.post, self.DDG_API,
            headers=self._headers(),
            proxies=self.proxy,
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        address = data.get("address", "")
        if not address:
            raise RuntimeError(f"DDG Email 创建别名失败: {r.text[:200]}")
        email = f"{address}@duck.com"
        print(f"[DDG Email] 创建别名: {email}")
        return MailboxAccount(
            email=email,
            account_id=address,
            extra={
                "mailbox_provider_key": "ddg_email_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "ddg_email",
                    "resource_type": "mailbox",
                    "resource_identifier": address,
                    "handle": email,
                    "display_name": email,
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        return set()

    def _imap_search_code(self, alias_email: str, timeout: int, code_pattern: str = None) -> str:
        import imaplib
        import email as email_lib
        import time

        if not self.imap_user or not self.imap_pass:
            raise RuntimeError("DDG Email 未配置 IMAP（ddg_imap_user / ddg_imap_pass），无法读取验证码")

        pattern = code_pattern or r'(?<!\d)(\d{6})(?!\d)'
        start = time.time()
        seen_ids: set[bytes] = set()
        baseline_done = False

        while time.time() - start < timeout:
            conn = None
            try:
                conn = imaplib.IMAP4_SSL(self.imap_host, 993, timeout=10)
                # 163/126 要求先发 ID 命令
                if any(h in self.imap_host for h in ("163.com", "126.com", "yeah.net")):
                    imaplib.Commands['ID'] = ('NONAUTH', 'AUTH', 'SELECTED')
                    conn._simple_command('ID', '("name" "IMAPClient" "version" "1.0")')
                conn.login(self.imap_user, self.imap_pass)
                conn.select("INBOX", readonly=True)

                _, msg_nums = conn.search(None, "ALL")
                ids = msg_nums[0].split() if msg_nums and msg_nums[0] else []

                # 首次轮询：把所有已有邮件标记为已读，只等新邮件
                if not baseline_done:
                    seen_ids = set(ids)
                    baseline_done = True
                    print(f"[DDG Email] IMAP baseline: {len(seen_ids)} existing emails skipped")
                    conn.logout()
                    conn = None
                    time.sleep(5)
                    continue

                for mid in reversed(ids[-30:]):
                    if mid in seen_ids:
                        continue
                    seen_ids.add(mid)

                    _, msg_data = conn.fetch(mid, "(RFC822)")
                    if not msg_data or not msg_data[0]:
                        continue
                    raw = msg_data[0][1]
                    msg = email_lib.message_from_bytes(raw)

                    # 检查是否是发给 alias 的（DDG 转发会保留原始 To）
                    to_addr = str(msg.get("To", "") or "").lower()
                    from_addr = str(msg.get("From", "") or "").lower()
                    subject = str(msg.get("Subject", "") or "")

                    # 只看发给 alias 或来自 openai/noreply 的
                    if alias_email.lower() not in to_addr and "openai" not in from_addr and "noreply" not in from_addr:
                        continue

                    # 提取正文
                    body_parts = []
                    if msg.is_multipart():
                        for part in msg.walk():
                            ct = part.get_content_type()
                            if ct in ("text/plain", "text/html"):
                                payload = part.get_payload(decode=True)
                                if payload:
                                    charset = part.get_content_charset() or "utf-8"
                                    body_parts.append(payload.decode(charset, errors="replace"))
                    else:
                        payload = msg.get_payload(decode=True)
                        if payload:
                            charset = msg.get_content_charset() or "utf-8"
                            body_parts.append(payload.decode(charset, errors="replace"))

                    combined = subject + " " + " ".join(body_parts)
                    # 去掉 style/script 标签内容，避免匹配 CSS 颜色值如 #000000
                    combined = re.sub(r'<style[^>]*>.*?</style>', '', combined, flags=re.DOTALL | re.IGNORECASE)
                    combined = re.sub(r'<script[^>]*>.*?</script>', '', combined, flags=re.DOTALL | re.IGNORECASE)
                    combined = re.sub(r'<[^>]+>', ' ', combined)
                    m = re.search(pattern, combined)
                    if m:
                        code = m.group(1) if m.groups() else m.group(0)
                        print(f"[DDG Email] IMAP 获取验证码: {code}")
                        return code

                conn.logout()
            except (imaplib.IMAP4.error, OSError) as e:
                print(f"[DDG Email] IMAP 连接异常: {e}")
            finally:
                if conn:
                    try:
                        conn.logout()
                    except Exception:
                        pass
            time.sleep(5)

        raise TimeoutError(f"DDG Email IMAP 等待验证码超时 ({timeout}s)")

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None,
                      code_pattern: str = None) -> str:
        return self._imap_search_code(account.email, timeout, code_pattern)


# ─────────────────────────────────────────────────────────────
# GptMailMailbox — GPTMail (mail.chatgpt.org.uk) 临时邮箱
# 适配自 grok-register-main/email_register.py 的 Codex 版本实现
# 流程: GET 首页(获取 gm_sid) → POST /api/inbox-token → GET /api/generate-email
#       轮询: GET /api/emails → GET /api/email/{id}
# ─────────────────────────────────────────────────────────────
class GptMailMailbox(BaseMailbox):
    """GPTMail (mail.chatgpt.org.uk) 临时邮箱服务。
    自动创建邮箱并轮询收件。支持6位数字码和字母数字混合码（兼容 xAI 等）。
    配置项: gptmail_api_base (默认 https://mail.chatgpt.org.uk)
    """

    DEFAULT_API_BASE = "https://mail.chatgpt.org.uk"

    _CHROME_PROFILES = [
        {
            "impersonate": "chrome131",
            "ua": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0.6778.140 Safari/537.36"),
            "sec_ch_ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
        },
        {
            "impersonate": "chrome133a",
            "ua": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/133.0.6943.98 Safari/537.36"),
            "sec_ch_ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
        },
        {
            "impersonate": "chrome136",
            "ua": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/136.0.7103.92 Safari/537.36"),
            "sec_ch_ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
        },
    ]

    def __init__(self, api_base: str = "", proxy: str = None):
        import random
        self.api_base = (api_base or self.DEFAULT_API_BASE).rstrip("/")
        self.proxy = str(proxy or "").strip() or None
        self._profile = random.choice(self._CHROME_PROFILES)
        self._session = None  # 延迟创建

    def _make_session(self):
        try:
            from curl_cffi import requests as curl_requests
            sess = curl_requests.Session(impersonate=self._profile["impersonate"])
        except ImportError:
            import requests
            sess = requests.Session()
        if self.proxy:
            p = self.proxy if "://" in self.proxy else f"http://{self.proxy}"
            sess.proxies = {"http": p, "https": p}
        sess.verify = False
        return sess

    def _ensure_session(self):
        if self._session is None:
            self._session = self._make_session()
        return self._session

    def _base_headers(self) -> dict:
        return {
            "User-Agent": self._profile["ua"],
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "sec-ch-ua": self._profile["sec_ch_ua"],
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "Origin": self.api_base,
            "Referer": f"{self.api_base}/",
        }

    def _create_inbox(self) -> tuple[str, str]:
        """创建临时邮箱，返回 (email, inbox_token)。"""
        import re as _re
        sess = self._ensure_session()
        # 第1步: 访问首页获取 gm_sid cookie
        try:
            sess.get(f"{self.api_base}/", timeout=15, verify=False)
        except Exception:
            pass
        # 第2步: 获取游客 token
        guest_token = None
        try:
            r = sess.post(
                f"{self.api_base}/api/inbox-token",
                json={},
                headers=self._base_headers(),
                timeout=15, verify=False,
            )
            if r.status_code == 200:
                guest_token = r.json().get("auth", {}).get("token")
        except Exception:
            pass
        # 第3步: 生成邮箱
        headers = self._base_headers()
        if guest_token:
            headers["X-Inbox-Token"] = guest_token
        r = sess.get(
            f"{self.api_base}/api/generate-email",
            headers=headers,
            timeout=15, verify=False,
        )
        if r.status_code not in (200, 201):
            raise RuntimeError(f"GPTMail 生成邮箱失败: {r.status_code} {r.text[:200]}")
        data = r.json()
        if not data.get("success"):
            raise RuntimeError(f"GPTMail generate-email 返回失败: {data.get('error', data)}")
        email = data.get("data", {}).get("email", "")
        token = (data.get("auth") or {}).get("token", "")
        if not email or not token:
            raise RuntimeError(f"GPTMail 返回邮箱或 token 为空: {data}")
        return email, token

    def get_email(self) -> MailboxAccount:
        email, token = self._create_inbox()
        return MailboxAccount(
            email=email,
            account_id=token,
            extra={
                "mailbox_provider_key": "gptmail_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "gptmail",
                    "resource_type": "mailbox",
                    "resource_identifier": token,
                    "handle": email,
                    "display_name": email,
                    "metadata": {"email": email, "inbox_token": token},
                },
            },
        )

    def _list_emails(self, account: MailboxAccount) -> list:
        """GET /api/emails?email=... 返回邮件列表。"""
        sess = self._ensure_session()
        try:
            r = sess.get(
                f"{self.api_base}/api/emails",
                params={"email": account.email},
                headers={
                    **self._base_headers(),
                    "X-Inbox-Token": account.account_id,
                    "Referer": f"{self.api_base}/zh/{account.email}",
                },
                timeout=30, verify=False,
            )
            print(f"    [GPTMail] API状态: {r.status_code}")
            if r.status_code == 200:
                d = r.json()
                if d.get("success"):
                    emails = d.get("data", {}).get("emails", []) or []
                    print(f"    [GPTMail] 获取到 {len(emails)} 封邮件")
                    return emails
                else:
                    print(f"    [GPTMail] API返回失败: {d.get('error', 'Unknown')}")
            else:
                print(f"    [GPTMail] API错误: {r.text[:200]}")
        except Exception as e:
            print(f"    [GPTMail] 获取邮件列表异常: {e}")
        return []

    def _fetch_body(self, msg_id: str, account: MailboxAccount) -> str:
        """GET /api/email/{msg_id} 返回邮件正文。"""
        sess = self._ensure_session()
        try:
            r = sess.get(
                f"{self.api_base}/api/email/{msg_id}",
                headers={
                    **self._base_headers(),
                    "X-Inbox-Token": account.account_id,
                    "Referer": f"{self.api_base}/",
                },
                timeout=30, verify=False,
            )
            if r.status_code == 200:
                d = r.json()
                if d.get("success"):
                    detail = d.get("data", {})
                    return detail.get("content") or detail.get("html_content") or ""
        except Exception:
            pass
        return ""

    def get_current_ids(self, account: MailboxAccount) -> set:
        mails = self._list_emails(account)
        return {str(m.get("id", "")) for m in mails if m.get("id")}

    @staticmethod
    def _extract_code(content: str, code_pattern: str = None) -> str | None:
        """从邮件内容中提取验证码，支持6位数字和字母数字混合格式。"""
        import re
        if not content:
            return None
        # 先清除 HTML 标签
        clean = re.sub(r"<[^>]+>", " ", content)
        clean = re.sub(r"\s+", " ", clean)

        if code_pattern:
            m = re.search(code_pattern, content, re.IGNORECASE)
            if m:
                return m.group(1) if m.groups() else m.group(0)
            return None

        # 策略1: OpenAI HTML 背景色标记内的6位数字
        m = re.search(r"background-color:\s*#F3F3F3[^>]*>[\s\S]*?(\d{6})[\s\S]*?</p>", content)
        if m:
            return m.group(1)
        # 策略2: xAI 上下文关键词后的 3-3 或 4-4 字母数字码
        m = re.search(
            r"(?:code|confirmation|验证码|validate|below)[:\s]+([A-Z0-9]{3,4}-[A-Z0-9]{3,4})",
            clean, re.IGNORECASE,
        )
        if m:
            return m.group(1).upper()
        # 策略3: 宽泛的 3-3/4-4 字母数字格式（避免 HTML 实体干扰）
        candidates = re.findall(r"([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", clean)
        for cand in candidates:
            if not re.search(r"[#&]", cand):
                return cand.upper()
        # 策略4: 通用6位数字
        for pat in [r">\s*(\d{6})\s*<", r"(?<!#)(?<!\d)(\d{6})(?!\d)"]:
            codes = re.findall(pat, content)
            for code in codes:
                if code != "177010":
                    return code
        return None

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 60, before_ids: set = None,
                      code_pattern: str = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        # 先检查已有邮件
        for mail in self._list_emails(account):
            mid = str(mail.get("id", ""))
            if not mid or mid in seen:
                continue
            seen.add(mid)
            body = self._fetch_body(mid, account)
            combined = str(mail.get("subject", "")) + " " + body
            if keyword and keyword.lower() not in combined.lower():
                continue
            code = self._extract_code(combined, code_pattern)
            if code:
                return code
        while time.time() - start < timeout:
            time.sleep(3)
            try:
                for mail in self._list_emails(account):
                    mid = str(mail.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    body = self._fetch_body(mid, account)
                    combined = str(mail.get("subject", "")) + " " + body
                    if keyword and keyword.lower() not in combined.lower():
                        continue
                    code = self._extract_code(combined, code_pattern)
                    if code:
                        return code
                    # 备用：从 subject 提取字母数字码
                    import re
                    m = re.search(r"([A-Z0-9]{3,4}-[A-Z0-9]{3,4})",
                                  str(mail.get("subject", "")))
                    if m:
                        return m.group(1)
            except Exception:
                pass
        raise TimeoutError(f"GPTMail 等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                for mail in self._list_emails(account):
                    mid = str(mail.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    body = self._fetch_body(mid, account)
                    combined = str(mail.get("subject", "")) + " " + body
                    link = _extract_verification_link(combined, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"GPTMail 等待验证链接超时 ({timeout}s)")


class DropMailMeMailbox(BaseMailbox):
    """DropMail.me — 完全免费，GraphQL API，需要免费 token（af_ 开头）"""

    DEFAULT_API_BASE = "https://dropmail.me/api/graphql"

    def __init__(self, proxy: str = None, api_token: str = "", api_url: str = ""):
        self.api_base = (api_url or self.DEFAULT_API_BASE).rstrip("/")
        self.api_token = api_token
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = __import__('requests').Session()
        self._session.headers.update({"Content-Type": "application/x-www-form-urlencoded"})
        self._email = None
        self._session_id = None

    def _request_with_fallback(self, method: str, url: str, **kwargs):
        """智能请求：先尝试代理，失败后自动 fallback 到直连"""
        import requests
        proxies = kwargs.pop('proxies', self.proxy)
        timeout = kwargs.pop('timeout', 30)
        
        try:
            r = self._session.request(method, url, proxies=proxies, timeout=timeout, **kwargs)
            r.raise_for_status()
            return r
        except (requests.exceptions.ProxyError, requests.exceptions.SSLError,
                requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if proxies:
                logger.warning(f"代理连接失败，fallback 到直连: {e}")
                r = self._session.request(method, url, proxies=None, timeout=timeout, **kwargs)
                r.raise_for_status()
                return r
            raise

    def _graphql(self, query: str, variables: dict = None):
        import requests
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        url = f"{self.api_base}/{self.api_token}" if self.api_token else self.api_base
        r = self._request_with_fallback("POST", url, data=payload)
        result = r.json()
        if "errors" in result:
            raise RuntimeError(f"DropMail.me GraphQL 错误: {result['errors']}")
        return result.get("data")

    def get_email(self) -> MailboxAccount:
        """创建会话并生成临时邮箱"""
        query = """
        mutation {
            introduceSession(input: {withAddress: true}) {
                id
                expiresAt
                addresses {
                    address
                    restoreKey
                }
            }
        }
        """
        data = self._graphql(query)
        session_data = data["introduceSession"]
        self._session_id = session_data["id"]
        self._email = session_data["addresses"][0]["address"]
        return MailboxAccount(
            email=self._email,
            account_id=self._session_id,
            extra={
                "mailbox_provider_key": "dropmail_me_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "dropmail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                },
                "restore_key": session_data["addresses"][0]["restoreKey"],
                "expires_at": session_data["expiresAt"],
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            query = """
            query ($id: ID!) {
                session(id: $id) {
                    mails {
                        id
                    }
                }
            }
            """
            variables = {"id": self._session_id or account.account_id}
            data = self._graphql(query, variables)
            mails = data["session"]["mails"]
            return {str(m["id"]) for m in mails}
        except Exception:
            return set()

    def _fetch_mail_body(self, mail_id: str, account: MailboxAccount = None) -> str:
        try:
            query = """
            query ($id: ID!) {
                session(id: $id) {
                    mails {
                        id
                        text
                        html
                    }
                }
            }
            """
            variables = {"id": self._session_id or account.account_id}
            data = self._graphql(query, variables)
            for mail in data["session"]["mails"]:
                if str(mail["id"]) == str(mail_id):
                    return mail.get("text") or mail.get("html") or ""
            return ""
        except Exception:
            return ""

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                query = """
                query ($id: ID!) {
                    session(id: $id) {
                        mails {
                            id
                            fromAddr
                            toAddr
                            headerSubject
                            text
                            html
                        }
                    }
                }
                """
                variables = {"id": self._session_id or account.account_id}
                data = self._graphql(query, variables)
                for mail in data["session"]["mails"]:
                    mid = str(mail["id"])
                    if mid in seen:
                        continue
                    seen.add(mid)
                    text = f"{mail.get('headerSubject', '')} {(mail.get('text') or mail.get('html') or '')}"
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    m = re.search(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)", text)
                    if m:
                        return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"DropMail.me 等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                query = """
                query ($id: ID!) {
                    session(id: $id) {
                        mails {
                            id
                            fromAddr
                            toAddr
                            headerSubject
                            text
                            html
                        }
                    }
                }
                """
                variables = {"id": self._session_id or account.account_id}
                data = self._graphql(query, variables)
                for mail in data["session"]["mails"]:
                    mid = str(mail["id"])
                    if mid in seen:
                        continue
                    seen.add(mid)
                    text = f"{mail.get('headerSubject', '')} {(mail.get('text') or mail.get('html') or '')}"
                    link = _extract_verification_link(text, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"DropMail.me 等待验证链接超时 ({timeout}s)")

class GuerrillaMailbox(BaseMailbox):
    """Guerrilla Mail — 完全免费，cookie 会话，无需认证"""

    DEFAULT_API_BASE = "https://api.guerrillamail.com/ajax.php"

    def __init__(self, proxy: str = None, api_url: str = ""):
        self.api_base = (api_url or self.DEFAULT_API_BASE).rstrip("/")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = __import__('requests').Session()
        self._email = None
        self._seq = 0

    def _request_with_fallback(self, method: str, url: str, **kwargs):
        """智能请求：先尝试代理，失败后自动 fallback 到直连"""
        import requests
        proxies = kwargs.pop('proxies', self.proxy)
        timeout = kwargs.pop('timeout', 15)
        
        # 第一次尝试：使用配置的代理（如果有）
        try:
            r = self._session.request(method, url, proxies=proxies, timeout=timeout, **kwargs)
            r.raise_for_status()
            return r
        except (requests.exceptions.ProxyError, requests.exceptions.SSLError, 
                requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            # 代理失败，retry 直连
            if proxies:
                logger.warning(f"代理连接失败，fallback 到直连: {e}")
                r = self._session.request(method, url, proxies=None, timeout=timeout, **kwargs)
                r.raise_for_status()
                return r
            raise

    def get_email(self) -> MailboxAccount:
        import requests
        params = {
            "f": "get_email_address",
            "ip": "127.0.0.1",
            "agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        r = self._request_with_fallback("GET", self.api_base, params=params)
        data = r.json()
        self._email = data.get("email_addr", "")
        if not self._email:
            raise RuntimeError(f"Guerrilla Mail 获取邮箱失败: {data}")
        return MailboxAccount(
            email=self._email,
            account_id=self._session.cookies.get("PHPSESSID", ""),
            extra={
                "mailbox_provider_key": "guerrillamail_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "guerrillamail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        import requests
        try:
            params = {
                "f": "check_email",
                "seq": str(self._seq),
                "ip": "127.0.0.1",
                "agent": "Mozilla/5.0",
            }
            r = self._request_with_fallback("GET", self.api_base, params=params, timeout=10)
            data = r.json()
            emails = data.get("list", [])
            if emails:
                self._seq = emails[-1]["mail_id"]
            return {str(m["mail_id"]) for m in emails}
        except Exception:
            return set()

    def _fetch_mail_body(self, mail_id: int) -> str:
        import requests
        try:
            params = {
                "f": "fetch_email",
                "email_id": str(mail_id),
                "ip": "127.0.0.1",
                "agent": "Mozilla/5.0",
            }
            r = self._request_with_fallback("GET", self.api_base, params=params, timeout=10)
            data = r.json()
            return data.get("mail_body") or data.get("html") or data.get("text") or ""
        except Exception:
            return ""

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                     timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                params = {
                    "f": "check_email",
                    "seq": str(self._seq),
                    "ip": "127.0.0.1",
                    "agent": "Mozilla/5.0",
                }
                r = self._request_with_fallback("GET", self.api_base, params=params, timeout=10)
                data = r.json()
                for mail in data.get("list", []):
                    mid = str(mail["mail_id"])
                    if mid in seen:
                        continue
                    seen.add(mid)
                    body = self._fetch_mail_body(mail["mail_id"])
                    text = f"{mail.get('mail_subject', '')} {body}"
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    m = re.search(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)", text)
                    if m:
                        return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Guerrilla Mail 等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                     timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                params = {
                    "f": "check_email",
                    "seq": str(self._seq),
                    "ip": "127.0.0.1",
                    "agent": "Mozilla/5.0",
                }
                r = self._request_with_fallback("GET", self.api_base, params=params, timeout=10)
                data = r.json()
                for mail in data.get("list", []):
                    mid = str(mail["mail_id"])
                    if mid in seen:
                        continue
                    seen.add(mid)
                    body = self._fetch_mail_body(mail["mail_id"])
                    text = f"{mail.get('mail_subject', '')} {body}"
                    link = _extract_verification_link(text, keyword)
                    if link:
                        return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Guerrilla Mail 等待验证链接超时 ({timeout}s)")


class MailTmMailbox(BaseMailbox):
    """Mail.tm — 完全免费，REST API，先创建账户再拿 token"""

    DEFAULT_API_BASE = "https://api.mail.tm"

    def __init__(self, proxy: str = None, api_url: str = "", password: str = ""):
        self.api_base = (api_url or self.DEFAULT_API_BASE).rstrip("/")
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._password = password or "TempMail123!"
        self._session = _create_high_concurrency_session(self.proxy)
        self._email = None
        self._token = None

    def _request_with_fallback(self, method: str, url: str, **kwargs):
        """智能请求：先尝试代理，失败后自动 fallback 到直连"""
        import requests
        proxies = kwargs.pop('proxies', self.proxy)
        timeout = kwargs.pop('timeout', 15)
        
        try:
            r = self._session.request(method, url, proxies=proxies, timeout=timeout, **kwargs)
            r.raise_for_status()
            return r
        except (requests.exceptions.ProxyError, requests.exceptions.SSLError,
                requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if proxies:
                logger.warning(f"代理连接失败，fallback 到直连: {e}")
                r = self._session.request(method, url, proxies=None, timeout=timeout, **kwargs)
                r.raise_for_status()
                return r
            raise

    def _post(self, endpoint: str, data: dict = None, headers: dict = None, auth: bool = False):
        import requests
        url = f"{self.api_base}{endpoint}"
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        if auth and self._token:
            hdrs["Authorization"] = f"Bearer {self._token}"
        method = "POST" if data is not None else "GET"
        r = self._request_with_fallback(method, url, json=data, headers=hdrs)
        return r.json() if r.content else {}

    def get_email(self) -> MailboxAccount:
        import requests, time
        # 1. 获取可用域名
        r = self._request_with_fallback("GET", f"{self.api_base}/domains", timeout=10)
        domains_data = r.json()
        domain = domains_data.get("hydra:member", [{}])[0].get("domain", "wshu.net")

        # 2. 创建账户
        self._email = f"temp_{int(time.time())}@{domain}"
        account_data = self._post("/accounts", {
            "address": self._email,
            "password": self._password,
        })
        # 3. 获取 token
        token_data = self._post("/token", {
            "address": self._email,
            "password": self._password,
        })
        self._token = token_data.get("token", "")
        if not self._token:
            raise RuntimeError(f"Mail.tm 获取 token 失败: {token_data}")

        return MailboxAccount(
            email=self._email,
            account_id=self._token,
            extra={
                "mailbox_provider_key": "mailtm_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "mailtm",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            headers = {"Authorization": f"Bearer {self._token or account.account_id}"}
            r = self._request_with_fallback("GET", f"{self.api_base}/messages", headers=headers, timeout=10)
            if r.status_code == 200:
                data = r.json()
                return {str(m.get("id", "")) for m in data.get("hydra:member", []) if m.get("id")}
        except Exception:
            pass
        return set()

    def _fetch_mail_body(self, mail_id: str, account: MailboxAccount = None) -> str:
        try:
            headers = {"Authorization": f"Bearer {self._token or (account.account_id if account else '')}"}
            r = self._request_with_fallback("GET", f"{self.api_base}/messages/{mail_id}", headers=headers, timeout=10)
            if r.status_code == 200:
                data = r.json()
                return data.get("text") or data.get("html") or ""
        except Exception:
            pass
        return ""

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        headers = {"Authorization": f"Bearer {self._token or account.account_id}"}
        while time.time() - start < timeout:
            try:
                r = self._request_with_fallback("GET", f"{self.api_base}/messages", headers=headers, timeout=10)
                if r.status_code == 200:
                    data = r.json()
                    for mail in data.get("hydra:member", []):
                        mid = str(mail.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        detail_r = self._request_with_fallback("GET", f"{self.api_base}/messages/{mid}", headers=headers, timeout=10)
                        text = ""
                        if detail_r.status_code == 200:
                            detail = detail_r.json()
                            text = f"{mail.get('subject', '')} {detail.get('text', '') or detail.get('html', '')}"
                        else:
                            text = mail.get("subject", "")
                        if keyword and keyword.lower() not in text.lower():
                            continue
                        m = re.search(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)", text)
                        if m:
                            return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Mail.tm 等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        headers = {"Authorization": f"Bearer {self._token or account.account_id}"}
        while time.time() - start < timeout:
            try:
                r = self._request_with_fallback("GET", f"{self.api_base}/messages", headers=headers, timeout=10)
                if r.status_code == 200:
                    data = r.json()
                    for mail in data.get("hydra:member", []):
                        mid = str(mail.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        detail_r = self._request_with_fallback("GET", f"{self.api_base}/messages/{mid}", headers=headers, timeout=10)
                        text = ""
                        if detail_r.status_code == 200:
                            detail = detail_r.json()
                            text = f"{mail.get('subject', '')} {detail.get('text', '') or detail.get('html', '')}"
                        else:
                            text = mail.get("subject", "")
                        link = _extract_verification_link(text, keyword)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Mail.tm 等待验证链接超时 ({timeout}s)")


class CatchmailIoMailbox(BaseMailbox):
    """Catchmail.io — 完全免费，无需认证，公开 API"""

    DEFAULT_API_BASE = "https://api.catchmail.io/api/v1"

    def __init__(self, proxy: str = None, api_url: str = "", domain: str = ""):
        self.api_base = (api_url or self.DEFAULT_API_BASE).rstrip("/")
        self.domain = domain or "catchmail.io"
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = __import__('requests').Session()
        self._email = None

    def _request_with_fallback(self, method: str, url: str, **kwargs):
        """智能请求：先尝试代理，失败后自动 fallback 到直连"""
        import requests
        proxies = kwargs.pop('proxies', self.proxy)
        timeout = kwargs.pop('timeout', 10)
        
        try:
            r = self._session.request(method, url, proxies=proxies, timeout=timeout, **kwargs)
            r.raise_for_status()
            return r
        except (requests.exceptions.ProxyError, requests.exceptions.SSLError,
                requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if proxies:
                logger.warning(f"代理连接失败，fallback 到直连: {e}")
                r = self._session.request(method, url, proxies=None, timeout=timeout, **kwargs)
                r.raise_for_status()
                return r
            raise

    def get_email(self) -> MailboxAccount:
        import time, random, string
        username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=12))
        self._email = f"{username}@{self.domain}"
        return MailboxAccount(
            email=self._email,
            account_id=self._email,
            extra={
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "catchmail_io",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                },
            },
        )

    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            r = self._request_with_fallback("GET", f"{self.api_base}/mailbox", params={"address": account.email})
            if r.status_code == 200:
                data = r.json()
                return {str(m.get("id", "")) for m in data.get("messages", []) if m.get("id")}
        except Exception:
            pass
        return set()

    def _fetch_mail_body(self, mail_id: str, account: MailboxAccount = None) -> str:
        try:
            email = account.email if account else self._email
            r = self._request_with_fallback("GET", f"{self.api_base}/message/{mail_id}", params={"mailbox": email})
            if r.status_code == 200:
                data = r.json()
                return data.get("text") or data.get("html") or data.get("body") or ""
        except Exception:
            pass
        return ""

    def wait_for_code(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None, code_pattern: str = None) -> str:
        import re, time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = self._request_with_fallback("GET", f"{self.api_base}/mailbox", params={"address": account.email})
                if r.status_code == 200:
                    data = r.json()
                    for mail in data.get("messages", []):
                        mid = str(mail.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        detail_r = self._request_with_fallback("GET", f"{self.api_base}/message/{mid}", params={"mailbox": account.email})
                        text = ""
                        if detail_r.status_code == 200:
                            detail = detail_r.json()
                            text = f"{mail.get('subject', '')} {(detail.get('text') or detail.get('html') or '')}"
                        else:
                            text = mail.get("subject", "")
                        if keyword and keyword.lower() not in text.lower():
                            continue
                        m = re.search(code_pattern or r"(?<!#)(?<!\d)(\d{6})(?!\d)", text)
                        if m:
                            return m.group(1) if m.groups() else m.group(0)
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Catchmail.io 等待验证码超时 ({timeout}s)")

    def wait_for_link(self, account: MailboxAccount, keyword: str = "",
                      timeout: int = 120, before_ids: set = None) -> str:
        import time
        seen = set(before_ids or [])
        start = time.time()
        while time.time() - start < timeout:
            try:
                r = self._request_with_fallback("GET", f"{self.api_base}/mailbox", params={"address": account.email})
                if r.status_code == 200:
                    data = r.json()
                    for mail in data.get("messages", []):
                        mid = str(mail.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        detail_r = self._request_with_fallback("GET", f"{self.api_base}/message/{mid}", params={"mailbox": account.email})
                        text = ""
                        if detail_r.status_code == 200:
                            detail = detail_r.json()
                            text = f"{mail.get('subject', '')} {(detail.get('text') or detail.get('html') or '')}"
                        else:
                            text = mail.get("subject", "")
                        link = _extract_verification_link(text, keyword)
                        if link:
                            return link
            except Exception:
                pass
            time.sleep(3)
        raise TimeoutError(f"Catchmail.io 等待验证链接超时 ({timeout}s)")
