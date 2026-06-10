"""Global defaults for registration hardening.

Values are stored in the app-wide config table and merged into each task's
runtime ``extra``. Task payload fields still win, so one-off overrides are easy.
"""
from __future__ import annotations

from typing import Any


GLOBAL_DEFAULTS = {
    # OTP extraction safety
    "otp_guard_enabled": "true",
    "otp_guard_blocklist": "111314",
    "otp_guard_repeat_ttl_seconds": "21600",
    "otp_guard_reject_cross_email_reuse": "true",
    "otp_require_before_ids": "true",
    "otp_disable_unpatterned_fallback_when_pattern_set": "true",

    # Mailbox-domain safety
    "mailbox_domain_guard_enabled": "true",
    "mailbox_domain_max_attempts": "8",
    "mailbox_blocked_domain_suffixes": "",
    "mailbox_blocked_domain_suffixes_trae": "",
    "mailbox_blocked_domain_suffixes_windsurf": "",
    "mailbox_blocked_domain_suffixes_cursor": "",
    "mailbox_blocked_domain_suffixes_kiro": "",
    "mailbox_blocked_domain_suffixes_grok": "",
    "mailbox_blocked_domain_suffixes_chatgpt": "",
    "mailbox_blocked_domain_suffixes_cerebras": "",
    "mailbox_blocked_domain_suffixes_blink": "",
    "mailbox_blocked_domain_suffixes_tavily": "",

    # Browser registration stability
    "browser_goto_retry_attempts": "3",
    "browser_goto_timeout_ms": "45000",
    "browser_send_code_retry_attempts": "3",
    "browser_send_code_confirm_timeout": "8",

    # Per-account retry for recoverable registration failures.
    "register_retry_attempts": "3",
}


def merge_registration_global_defaults(extra: dict[str, Any] | None) -> dict[str, Any]:
    from core.config_store import config_store

    merged: dict[str, Any] = dict(GLOBAL_DEFAULTS)
    stored = config_store.get_all()
    for key in GLOBAL_DEFAULTS:
        if key in stored and stored[key] not in (None, ""):
            merged[key] = stored[key]
    merged.update(dict(extra or {}))
    return merged
