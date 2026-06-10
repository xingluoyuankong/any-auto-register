"""Global safeguards for mailbox OTP extraction.

The mailbox providers can expose stale messages or list snippets. This guard
prevents a stale/fixed numeric value from being reused as if it were a fresh OTP.
"""
from __future__ import annotations

import time
from typing import Any, Callable


_RECENT_CODES: dict[str, list[dict[str, Any]]] = {}


def _truthy(value: Any, default: bool = True) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否"}


def _int_value(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _log(log_fn: Callable[[str], None] | None, message: str) -> None:
    if log_fn:
        try:
            log_fn(message)
        except Exception:
            pass


def _email_from(account: Any = None, ctx: Any = None) -> str:
    if account is not None:
        email = str(getattr(account, "email", "") or "").strip().lower()
        if email:
            return email
    identity = getattr(ctx, "identity", None)
    return str(getattr(identity, "email", "") or getattr(ctx, "email", "") or "").strip().lower()


def validate_and_record_otp_code(
    code: Any,
    *,
    ctx: Any = None,
    account: Any = None,
    provider: str = "",
    log_fn: Callable[[str], None] | None = None,
) -> bool:
    """Return True when the OTP is safe to use, otherwise log and reject it."""
    normalized = str(code or "").strip()
    if not normalized:
        return False

    extra = dict(getattr(ctx, "extra", {}) or {})
    if not extra:
        try:
            from core.registration.global_defaults import merge_registration_global_defaults
            extra = merge_registration_global_defaults({})
        except Exception:
            extra = {}
    if not _truthy(extra.get("otp_guard_enabled"), True):
        return True

    blocklist = {
        item.strip()
        for item in str(extra.get("otp_guard_blocklist") or "111314").split(",")
        if item.strip()
    }
    if normalized in blocklist:
        _log(log_fn, f"[OTP Guard] 拒绝疑似固定/旧验证码: {normalized}")
        return False

    now = time.time()
    ttl_seconds = _int_value(extra.get("otp_guard_repeat_ttl_seconds"), 6 * 60 * 60)
    reject_cross_email_reuse = _truthy(extra.get("otp_guard_reject_cross_email_reuse"), True)
    email = _email_from(account, ctx)
    platform = str(getattr(ctx, "platform_name", "") or "").strip()
    account_extra = getattr(account, "extra", None) or {}
    provider = str((provider or account_extra.get("mailbox_provider_key", "")) if account is not None else provider).strip()

    entries = [
        item
        for item in _RECENT_CODES.get(normalized, [])
        if now - float(item.get("ts", 0)) <= ttl_seconds
    ]

    if reject_cross_email_reuse:
        for item in entries:
            prior_email = str(item.get("email", "")).strip().lower()
            # 只拒绝跨邮箱重复使用，同一邮箱内的重复调用不拒绝
            # （同一邮箱的重复可能是代码调用链导致的，或网络重试，这是正常的）
            if email and prior_email and prior_email != email:
                _log(
                    log_fn,
                    f"[OTP Guard] 拒绝跨邮箱重复验证码 {normalized}: "
                    f"已在 {prior_email} 使用过，本次邮箱 {email}",
                )
                _RECENT_CODES[normalized] = entries
                return False

    entries.append({
        "email": email,
        "provider": provider,
        "platform": platform,
        "ts": now,
    })
    _RECENT_CODES[normalized] = entries[-20:]
    return True
