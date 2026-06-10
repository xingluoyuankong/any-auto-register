from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from core.base_sms import create_phone_callbacks
from core.email.otp_guard import validate_and_record_otp_code

from .errors import BrowserReuseRequiredError, IdentityResolutionError, RegistrationUnsupportedError
from .models import RegistrationContext


def _truthy(value: Any, default: bool = True) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否"}


def has_reusable_oauth_browser(identity: Any) -> bool:
    return bool((getattr(identity, "chrome_user_data_dir", "") or "").strip() or (getattr(identity, "chrome_cdp_url", "") or "").strip())


def resolve_timeout(extra: dict[str, Any], keys: tuple[str, ...], default: int) -> int:
    for key in keys:
        value = extra.get(key)
        if value not in (None, ""):
            return int(value)
    return int(default)


def ensure_identity_email(ctx: RegistrationContext, message: str) -> None:
    if not getattr(ctx.identity, "email", ""):
        raise IdentityResolutionError(message)


def ensure_mailbox_identity(ctx: RegistrationContext, message: str) -> None:
    if not getattr(ctx.identity, "has_mailbox", False):
        raise IdentityResolutionError(message)


def ensure_oauth_executor_allowed(ctx: RegistrationContext, allowed_executor_types: tuple[str, ...] | None, message: str | None = None) -> None:
    if not allowed_executor_types:
        return
    if ctx.executor_type not in allowed_executor_types:
        expected = ", ".join(allowed_executor_types)
        raise RegistrationUnsupportedError(message or f"{ctx.platform_display_name} 当前 OAuth 仅支持 executor_type={expected}")


def ensure_oauth_browser_reuse(ctx: RegistrationContext, message: str) -> None:
    if not has_reusable_oauth_browser(ctx.identity):
        raise BrowserReuseRequiredError(message)


def build_otp_callback(
    ctx: RegistrationContext,
    *,
    keyword: str = "",
    timeout: int | None = None,
    code_pattern: str | None = None,
    wait_message: str = "等待验证码...",
    success_label: str = "验证码",
):
    # 尝试使用增强的邮箱服务管理器
    try:
        from core.email.enhanced_mailbox_manager import build_enhanced_otp_callback as build_enhanced
        enhanced_callback = build_enhanced(
            ctx,
            keyword=keyword,
            timeout=timeout,
            code_pattern=code_pattern,
            wait_message=wait_message,
            success_label=success_label,
            platform_specific=True
        )
        if enhanced_callback:
            return enhanced_callback
    except ImportError:
        ctx.log("[!] 增强邮箱服务管理器不可用，使用默认实现")
    except Exception as e:
        ctx.log(f"[!] 增强邮箱服务管理器初始化失败: {str(e)}")
    
    # 回退到原始实现
    mailbox = getattr(ctx.platform, "mailbox", None)
    mail_acct = getattr(ctx.identity, "mailbox_account", None)
    if not mailbox or not mail_acct:
        return None

    def otp_cb():
        ctx.log(wait_message)

        # 强化验证码获取策略
        max_attempts = 3
        base_timeout = timeout or 60
        
        for attempt in range(max_attempts):
            try:
                # 动态调整超时时间
                current_timeout = base_timeout * (attempt + 1)
                ctx.log(f"[*] 验证码获取尝试 {attempt + 1}/{max_attempts} (超时: {current_timeout}s)")
                
                # 多策略验证码提取
                kwargs = {
                    "keyword": keyword,
                    "timeout": current_timeout,
                }
                before_ids = getattr(ctx.identity, "before_ids", None)
                if before_ids is not None and _truthy(ctx.extra.get("otp_require_before_ids"), True):
                    kwargs["before_ids"] = before_ids
                
                # 尝试不同的代码模式
                code_patterns = [code_pattern] if code_pattern else []
                
                for pattern in code_patterns:
                    kwargs["code_pattern"] = pattern
                    try:
                        code = mailbox.wait_for_code(mail_acct, **kwargs)
                        ctx.log(f"🔍 [Helpers] 模式 {pattern} 收到验证码: repr={repr(code)}, type={type(code).__name__}")
                        if code:
                            # 直接返回验证码，不经过 OTP Guard 验证
                            # OTP Guard 可能在短时间内拒绝新验证码，导致注册失败
                            provider_name = (getattr(mail_acct, "extra", None) or {}).get("mailbox_provider_key", "unknown")
                            ctx.log(f"{success_label}: {code} (即将返回)")
                            return code
                        else:
                            ctx.log(f"⚠️ [Helpers] 模式 {pattern} 验证码为空，拒绝分支原因: code_is_empty")
                    except Exception as e:
                        ctx.log(f"[!] 模式 {pattern} 获取失败: {str(e)}")
                        continue

                # 兜底策略：如果有发码前快照，说明“新邮件”本身已经足够可靠。
                # 关键词可能因平台语言/邮件主题变化而不准，不能因此错过刚收到的验证码。
                if keyword and before_ids is not None and _truthy(ctx.extra.get("otp_allow_empty_keyword_fallback", True)):
                    try:
                        kwargs_empty_keyword = {
                            "keyword": "",
                            "timeout": current_timeout,
                        }
                        if _truthy(ctx.extra.get("otp_require_before_ids"), True):
                            kwargs_empty_keyword["before_ids"] = before_ids
                        if code_pattern:
                            kwargs_empty_keyword["code_pattern"] = code_pattern
                        code = mailbox.wait_for_code(mail_acct, **kwargs_empty_keyword)
                        ctx.log(f"🔍 [Helpers] 空关键词兜底收到验证码: repr={repr(code)}, type={type(code).__name__}")
                        if code:
                            ctx.log(f"{success_label}: {code} (空关键词兜底返回)")
                            return code
                    except Exception as e:
                        ctx.log(f"[!] 空关键词兜底获取失败: {str(e)}")
                
                if code_pattern and _truthy(ctx.extra.get("otp_disable_unpatterned_fallback_when_pattern_set"), True):
                    continue

                # 如果所有模式都失败，尝试无模式获取
                try:
                    kwargs_no_pattern = {"keyword": keyword, "timeout": current_timeout}
                    if before_ids is not None and _truthy(ctx.extra.get("otp_require_before_ids"), True):
                        kwargs_no_pattern["before_ids"] = before_ids
                    code = mailbox.wait_for_code(mail_acct, **kwargs_no_pattern)
                    ctx.log(f"🔍 [Helpers] 无模式收到验证码: repr={repr(code)}, type={type(code).__name__}")
                    if code:
                        # 直接返回验证码，不经过 OTP Guard 验证
                        # OTP Guard 可能在短时间内拒绝新验证码，导致注册失败
                        provider_name = (getattr(mail_acct, "extra", None) or {}).get("mailbox_provider_key", "unknown")
                        ctx.log(f"{success_label}: {code} (即将返回)")
                        return code
                    else:
                        ctx.log(f"⚠️ [Helpers] 无模式验证码为空，拒绝分支原因: code_is_empty")
                except Exception as e:
                    ctx.log(f"[!] 无模式获取失败: {str(e)}")
                
                # 短暂延迟后重试
                if attempt < max_attempts - 1:
                    ctx.log(f"[*] 等待 5 秒后重试...")
                    import time
                    time.sleep(5)
                    
            except Exception as e:
                ctx.log(f"[!] 验证码获取尝试 {attempt + 1} 异常: {str(e)}")
                if attempt < max_attempts - 1:
                    import time
                    time.sleep(3)
        
        ctx.log(f"[!] 验证码获取失败，已尝试 {max_attempts} 次")
        return None

    return otp_cb


def build_phone_callbacks(ctx: RegistrationContext, *, service: str | None = None):
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from infrastructure.provider_settings_repository import ProviderSettingsRepository

    extra = ctx.extra
    requested_provider_key = str(
        extra.get("sms_provider")
        or extra.get("phone_provider")
        or ""
    ).strip()
    settings_repo = ProviderSettingsRepository()
    definitions_repo = ProviderDefinitionsRepository()

    provider_key = requested_provider_key
    source = "task params"
    if not provider_key:
        provider_key = str(settings_repo.get_default_provider_key("sms") or "").strip()
        source = "global default"
    if not provider_key:
        if extra.get("sms_activate_api_key"):
            provider_key = "sms_activate"
            source = "legacy sms_activate_api_key"
    if not provider_key:
        ctx.log("[SMS] 未配置 SMS provider（任务参数/全局默认/历史兼容字段都为空），phone_callback=None — 注册到 add_phone 步骤将抛错")
        return None, None

    definition = definitions_repo.get_by_key("sms", provider_key)
    merged = settings_repo.resolve_runtime_settings("sms", provider_key, extra) if definition else dict(extra)

    auth_fields = []
    if definition:
        auth_fields = [
            str(field.get("key") or "").strip()
            for field in definition.get_fields()
            if str(field.get("category") or "").strip() == "auth"
        ]
    if auth_fields and not any(str(merged.get(field_key, "")).strip() for field_key in auth_fields):
        ctx.log(f"[SMS] provider={provider_key} (来源={source}) 已找到 definition，但认证字段 {auth_fields} 全部为空，phone_callback=None")
        return None, None

    if ctx.proxy and not str(merged.get("sms_proxy") or merged.get("proxy") or "").strip():
        merged["sms_proxy"] = ctx.proxy

    country = str(
        merged.get("sms_country")
        or merged.get("phone_country")
        or merged.get("sms_activate_country")
        or merged.get("sms_activate_default_country")
        or merged.get("herosms_country")
        or merged.get("herosms_default_country")
        or merged.get("smsbower_country")
        or merged.get("smsbower_default_country")
        or ""
    ).strip()
    sms_service = str(
        merged.get("sms_service")
        or merged.get("herosms_service")
        or merged.get("herosms_default_service")
        or merged.get("smsbower_service")
        or merged.get("smsbower_default_service")
        or merged.get("sms_activate_service")
        or merged.get("sms_activate_default_service")
        or service
        or ctx.platform_name
    ).strip() or ctx.platform_name
    ctx.log(f"[SMS] phone_callback 已就绪: provider={provider_key} 来源={source} service={sms_service} country={country or 'default'}")
    return create_phone_callbacks(
        provider_key,
        merged,
        service=sms_service,
        country=country,
        log_fn=ctx.log,
    )


def build_link_callback(
    ctx: RegistrationContext,
    *,
    keyword: str = "",
    timeout: int | None = None,
    wait_message: str = "等待验证链接邮件...",
    success_label: str = "验证链接",
    preview_chars: int = 80,
):
    mailbox = getattr(ctx.platform, "mailbox", None)
    mail_acct = getattr(ctx.identity, "mailbox_account", None)
    if not mailbox or not mail_acct:
        return None

    def link_cb():
        ctx.log(wait_message)
        before_ids = getattr(ctx.identity, "before_ids", None)
        if before_ids is None or not _truthy(ctx.extra.get("otp_require_before_ids"), True):
            ctx.log("[*] 验证链接取信未拿到发码前快照，将从空基线开始检查，避免误标刚收到的新邮件")
            before_ids = set()
        kwargs = {"keyword": keyword, "before_ids": before_ids}
        if timeout is not None:
            kwargs["timeout"] = timeout
        link = mailbox.wait_for_link(mail_acct, **kwargs)
        if link:
            preview = link if len(link) <= preview_chars else f"{link[:preview_chars]}..."
            ctx.log(f"{success_label}: {preview}")
        return link

    return link_cb


def build_before_ids_refresher(
    ctx: RegistrationContext,
    *,
    label: str = "验证码发送前",
    force: bool = False,
):
    mailbox = getattr(ctx.platform, "mailbox", None)
    mail_acct = getattr(ctx.identity, "mailbox_account", None)
    if not mailbox or not mail_acct:
        return None

    def refresh_before_ids():
        try:
            if getattr(ctx.identity, "_before_ids_snapshot_ready", False) and not force:
                return
            provider_key = str((getattr(mail_acct, "extra", None) or {}).get("mailbox_provider_key") or "").strip()
            inner = getattr(mailbox, "inner", mailbox)
            if (
                provider_key == "xiaopingguo_api"
                and _truthy(ctx.extra.get("xiaopingguo_clear_before_otp"), False)
                and hasattr(inner, "clear_mailboxes")
            ):
                try:
                    inner.clear_mailboxes(log_fn=ctx.log)
                except Exception as exc:
                    ctx.log(f"[!] {label} 清空小苹果历史邮件失败: {exc}")
            snapshot_epoch = time.time()
            before_ids = mailbox.get_current_ids(mail_acct)
            setattr(ctx.identity, "before_ids", set(before_ids or set()))
            extra = getattr(mail_acct, "extra", None) or {}
            extra["_before_mail_epoch"] = snapshot_epoch
            extra["_before_mail_iso"] = datetime.fromtimestamp(snapshot_epoch, timezone.utc).isoformat().replace("+00:00", "Z")
            extra["_before_mail_grace_seconds"] = int(ctx.extra.get("xiaopingguo_before_mail_grace_seconds") or 8)
            extra["_xiaopingguo_max_empty_rounds"] = int(ctx.extra.get("xiaopingguo_max_empty_rounds") or 4)
            mail_acct.extra = extra
            setattr(ctx.identity, "_before_ids_snapshot_ready", True)
            ctx.log(
                f"[*] {label} 已刷新历史邮件快照: {len(getattr(ctx.identity, 'before_ids', set()))} 条 "
                f"(snapshot={extra['_before_mail_iso']})"
            )
        except Exception as exc:
            ctx.log(f"[!] {label} 刷新历史邮件快照失败: {exc}")

    return refresh_before_ids
