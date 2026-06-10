"""Mailbox-domain risk checks for platforms with strict signup filtering."""
from __future__ import annotations

import json
import os
import time


def _truthy(value, default: bool = True) -> bool:
    if value in (None, ""):
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() not in {"0", "false", "no", "off", "否"}


def _int_value(value, default: int) -> int:
    try:
        return max(int(value), 0)
    except Exception:
        return int(default)


_DEFAULT_TRAE_BLOCKED_SUFFIXES = {
    "arpa",
    "ip6.arpa",
    "eu.cc",
    "guerrillamailblock.com",
    "guerrillamail.com",
    "guerrillamail.net",
    "guerrillamail.org",
    "guerrillamail.de",
    "guerrillamail.biz",
    "guerrillamail.info",
    "guerrillamail.co",
    "grr.la",
    "sharklasers.com",
    "spam4.me",
}


# 默认策略改为“宽松优先”：
# - 仅在较短窗口内高频重复命中时才触发本地临时风控
# - 避免把仍可继续尝试的邮箱资源池过早、过久地本地封禁
_DEFAULT_RISK_WINDOW_SECONDS = 3 * 60
_DEFAULT_RISK_THRESHOLD = 20
_DEFAULT_RISK_BLOCK_SECONDS = 5 * 60


def _email_domain(email: str) -> str:
    if "@" not in str(email or ""):
        return ""
    return str(email or "").rsplit("@", 1)[1].strip().lower().strip(".")


def _platform_key(prefix: str, platform: str) -> str:
    normalized = str(platform or "").strip().lower().replace("-", "_")
    return f"{prefix}_{normalized}" if normalized else prefix


def _guard_setting(extra: dict, key: str, default: int) -> int:
    extra = dict(extra or {})
    platform = str(extra.get("_platform_name") or "").strip().lower().replace("-", "_")
    platform_key = f"{key}_{platform}" if platform else ""

    for candidate in (platform_key, key):
        if candidate and extra.get(candidate) not in (None, ""):
            return _int_value(extra.get(candidate), default)

    env_key = key.upper()
    env_platform_key = f"{env_key}_{platform.upper()}" if platform else ""
    for candidate in (env_platform_key, env_key):
        if candidate and os.environ.get(candidate) not in (None, ""):
            return _int_value(os.environ.get(candidate), default)

    try:
        from core.config_store import config_store
        for candidate in (platform_key, key):
            if candidate:
                value = config_store.get(candidate, "")
                if value not in (None, ""):
                    return _int_value(value, default)
    except Exception:
        pass

    return int(default)


def _risk_window_seconds(extra: dict) -> int:
    return _guard_setting(extra, "mailbox_domain_risk_window_seconds", _DEFAULT_RISK_WINDOW_SECONDS)


def _risk_threshold(extra: dict) -> int:
    return max(_guard_setting(extra, "mailbox_domain_risk_threshold", _DEFAULT_RISK_THRESHOLD), 1)


def _risk_block_seconds(extra: dict) -> int:
    return _guard_setting(extra, "mailbox_domain_risk_block_seconds", _DEFAULT_RISK_BLOCK_SECONDS)


def _risk_store_key(platform_name: str) -> str:
    return _platform_key("mailbox_domain_risk_state", platform_name)


def _load_risk_state(platform_name: str) -> dict[str, dict]:
    try:
        from core.config_store import config_store
        raw = config_store.get(_risk_store_key(platform_name), "")
        data = json.loads(raw) if raw else {}
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_risk_state(platform_name: str, state: dict[str, dict]) -> None:
    from core.config_store import config_store
    config_store.set(_risk_store_key(platform_name), json.dumps(state, ensure_ascii=False, separators=(",", ":")))


def _prune_risk_state(state: dict[str, dict], *, now: int, window_seconds: int, block_seconds: int) -> dict[str, dict]:
    pruned: dict[str, dict] = {}
    max_age = max(window_seconds, block_seconds, 3600)
    for domain, item in (state or {}).items():
        if not isinstance(item, dict):
            continue
        last_seen = _int_value(item.get("last_seen_at"), 0)
        blocked_until = _int_value(item.get("blocked_until"), 0)
        if blocked_until > now or (last_seen and now - last_seen <= max_age):
            pruned[domain] = item
    return pruned


def _temporary_block_reason(domain: str, *, platform_name: str, extra: dict) -> str:
    if not _truthy(dict(extra or {}).get("mailbox_domain_temporary_block_enabled"), True):
        return ""
    state = _load_risk_state(platform_name)
    now = int(time.time())
    window_seconds = _risk_window_seconds(extra)
    block_seconds = _risk_block_seconds(extra)
    pruned = _prune_risk_state(state, now=now, window_seconds=window_seconds, block_seconds=block_seconds)
    if pruned != state:
        try:
            _save_risk_state(platform_name, pruned)
        except Exception:
            pass
    item = pruned.get(domain) or {}
    blocked_until = _int_value(item.get("blocked_until"), 0)
    if blocked_until > now:
        remaining_minutes = max((blocked_until - now + 59) // 60, 1)
        return f"邮箱域名 {domain} 在短时间内命中风险过于频繁，已临时风控约 {remaining_minutes} 分钟"
    return ""


def remember_blocked_mailbox_domain(email_or_domain: str, *, platform_name: str = "", reason: str = "", log_fn=print) -> str:
    """Record mailbox-domain risk with a temporary, frequency-based guard instead of permanent blocking."""
    raw = str(email_or_domain or "").strip().lower()
    domain = _email_domain(raw) or raw.strip(".")
    if not domain:
        return ""
    try:
        extra = {"_platform_name": platform_name} if platform_name else {}
        if not _truthy(extra.get("mailbox_domain_guard_enabled"), True):
            return domain
        if not _truthy(extra.get("mailbox_domain_temporary_block_enabled"), True):
            return domain
        window_seconds = _risk_window_seconds(extra)
        threshold = _risk_threshold(extra)
        block_seconds = _risk_block_seconds(extra)
        now = int(time.time())
        state = _prune_risk_state(
            _load_risk_state(platform_name),
            now=now,
            window_seconds=window_seconds,
            block_seconds=block_seconds,
        )
        item = state.get(domain) if isinstance(state.get(domain), dict) else {}
        hits = []
        for hit in item.get("hits", []) or []:
            try:
                ts = int(hit)
            except Exception:
                continue
            if now - ts <= window_seconds:
                hits.append(ts)
        hits.append(now)
        blocked_until = _int_value(item.get("blocked_until"), 0)
        newly_blocked = False
        if len(hits) >= threshold:
            candidate_until = now + block_seconds
            if candidate_until > blocked_until:
                blocked_until = candidate_until
                newly_blocked = True
        state[domain] = {
            "hits": hits,
            "last_seen_at": now,
            "blocked_until": blocked_until,
            "reason": str(reason or item.get("reason") or ""),
        }
        _save_risk_state(platform_name, state)
        if log_fn:
            scope = platform_name or "global"
            if newly_blocked:
                log_fn(
                    f"[MailboxDomainGuard] {scope} 域名 {domain} 在 {window_seconds // 60} 分钟内累计触发 {len(hits)} 次，"
                    f"已临时风控 {max(block_seconds // 60, 1)} 分钟"
                    + (f" ({reason})" if reason else "")
                )
            else:
                log_fn(
                    f"[MailboxDomainGuard] 记录 {scope} 风险邮箱域名事件: {domain}"
                    f" ({len(hits)}/{threshold})"
                    + (f" ({reason})" if reason else "")
                )
    except Exception as exc:
        if log_fn:
            log_fn(f"[MailboxDomainGuard] 记录风险邮箱域名失败: {domain} -> {exc}")
    return domain


def _split_suffixes(raw: str) -> set[str]:
    return {
        item.strip().lower().lstrip(".")
        for item in str(raw or "").split(",")
        if item.strip()
    }


def _configured_suffixes(extra: dict) -> set[str]:
    platform = str(extra.get("_platform_name") or "").strip().lower().replace("-", "_")
    platform_key = f"mailbox_blocked_domain_suffixes_{platform}" if platform else ""
    suffixes: set[str] = set()

    if platform_key:
        suffixes.update(_split_suffixes(extra.get(platform_key, "")))
    suffixes.update(_split_suffixes(extra.get("mailbox_blocked_domain_suffixes", "")))
    suffixes.update(_split_suffixes(extra.get("blocked_mailbox_domain_suffixes", "")))
    suffixes.update(_split_suffixes(os.environ.get("MAILBOX_BLOCKED_DOMAIN_SUFFIXES", "")))

    try:
        from core.config_store import config_store
        if platform_key:
            suffixes.update(_split_suffixes(config_store.get(platform_key, "")))
        suffixes.update(_split_suffixes(config_store.get("mailbox_blocked_domain_suffixes", "")))
    except Exception:
        pass

    return suffixes


def mailbox_domain_reject_reason(email: str, *, platform_name: str = "", extra: dict | None = None) -> str:
    """Return a human-readable reject reason for risky mailbox domains."""
    extra = dict(extra or {})
    if not extra:
        extra = {}
    if not _truthy(extra.get("mailbox_domain_guard_enabled"), True):
        return ""

    domain = _email_domain(email)
    if not domain:
        return ""

    platform = str(platform_name or extra.get("_platform_name") or "").strip().lower()
    if platform and not extra.get("_platform_name"):
        extra["_platform_name"] = platform
    blocked_suffixes = _configured_suffixes(extra)
    if platform == "trae":
        blocked_suffixes.update(_DEFAULT_TRAE_BLOCKED_SUFFIXES)

    for suffix in blocked_suffixes:
        if domain == suffix or domain.endswith(f".{suffix}"):
            return f"邮箱域名 {domain} 命中高风险后缀 .{suffix}"

    temporary_reason = _temporary_block_reason(domain, platform_name=platform, extra=extra)
    if temporary_reason:
        return temporary_reason

    if platform == "trae" and _truthy(extra.get("mailbox_domain_guard_strict_trae"), False) and domain.count(".") >= 8:
        return f"邮箱域名 {domain} 层级异常，容易被 Trae 判定为风险域名"

    return ""
