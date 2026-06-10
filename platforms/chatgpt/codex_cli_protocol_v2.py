"""
ChatGPT 协议模式 2：对齐「GPT注册机-多线程」脚本 (gpt.py) 的 HTTP 流程。

要点（与默认 RegistrationEngine 的差异）：
- 直接使用 Codex CLI 的 Hydra OAuth 授权页获取 oai-did，不经 chatgpt.com NextAuth；
- Sentinel 使用极简载荷 ``{"p":"","id":<did>,"flow":"authorize_continue"}``，返回 token 组装为
  ``openai-sentinel-token``（p/t 为空），与 gpt.py 一致；
- 全链路 curl_cffi ``impersonate="safari"``。

启用方式：平台 RegisterConfig.extra 中设置 ``chatgpt_protocol_mode`` 为 ``2``（或 ``v2`` / ``codex_cli``）。
"""

from __future__ import annotations

import json
import logging
import random
import re
import secrets
import string
import time
import urllib.parse
import uuid
from typing import Any, Callable, Optional

from curl_cffi import requests as cffi_requests

from platforms.chatgpt.constants import (
    CHATGPT_APP,
    CODEX_CLIENT_ID,
    CODEX_REDIRECT_URI,
    CODEX_SCOPE,
    OPENAI_API_ENDPOINTS,
    OPENAI_AUTH,
    SENTINEL_FRAME_URL,
    generate_random_user_info,
)
from platforms.chatgpt.oauth import generate_oauth_url, submit_callback_url
from platforms.chatgpt.register import RegistrationResult, _generate_datadog_trace_headers

logger = logging.getLogger(__name__)


def _email_domain(email: str) -> str:
    raw = str(email or "").strip().lower()
    if "@" not in raw:
        return ""
    return raw.rsplit("@", 1)[1].strip().strip(".")


def _looks_like_disposable_domain(domain: str) -> bool:
    text = str(domain or "").strip().lower()
    if not text:
        return False
    markers = (
        "temp", "mail", "inbox", "used", "spam", "fake", "disposable", "burner",
        "minute", "drop", "anon", "random", "guerrilla", "linshi", "moakt",
        "mailtm", "tempmail", "yopmail", "sharklasers", "grr", "nowmymail",
        "qqgh", "eu.cc", "ggff", "usedus",
    )
    return any(marker in text for marker in markers)


def _mask_header_value(value: str, *, left: int = 24, right: int = 12) -> str:
    text = str(value or "")
    if len(text) <= left + right + 3:
        return text
    return f"{text[:left]}...{text[-right:]}"


def _response_cookie_names(resp: Any) -> list[str]:
    try:
        raw = str(resp.headers.get("set-cookie") or "")
    except Exception:
        raw = ""
    if not raw:
        return []
    names: list[str] = []
    for chunk in raw.split(","):
        piece = chunk.strip()
        if not piece or "=" not in piece:
            continue
        key = piece.split("=", 1)[0].strip()
        if key and ";" not in key and key not in names:
            names.append(key)
    return names


def _build_register_failure_evidence(*, status_code: int, body_text: str, register_domain: str, local_part: str, disposable_like: bool, response_cookie_names: list[str], request_cookie_names: list[str], did_present: bool, signup_status: int, processing_ms: str, x_request_id: str) -> tuple[str, str]:
    lower_body = str(body_text or "").lower()
    tags: list[str] = []
    reasons: list[str] = []
    exclusions: list[str] = []

    if did_present:
        exclusions.append("已拿到 oai-did")
    if signup_status == 200:
        exclusions.append("authorize/continue 已成功")
    if status_code == 400:
        exclusions.append("不是网络超时/TLS 失败")
    if processing_ms:
        reasons.append(f"openai-processing-ms={processing_ms}")
    if x_request_id:
        reasons.append(f"x-request-id={x_request_id}")

    if "failed to create account" in lower_body or "invalid_request_error" in lower_body:
        tags.append("server_business_reject")
        reasons.append("服务端返回 failed to create account / invalid_request_error")

    trusted_non_disposable_domains = {
        "outlook.com", "hotmail.com", "live.com", "gmail.com", "yahoo.com", "icloud.com", "aol.com"
    }
    if disposable_like:
        tags.append("disposable_domain_signal")
        reasons.append(f"域名命中一次性邮箱特征: {register_domain}")
    elif register_domain in trusted_non_disposable_domains:
        tags.append(f"trusted_domain:{register_domain}")
        reasons.append(f"域名属于常见主流邮箱: {register_domain}")

    if "+" in local_part:
        tags.append("plus_alias_localpart")
        reasons.append("邮箱本地部分含 +alias")

    if did_present and signup_status == 200 and status_code == 400:
        tags.append("register_stage_only_failure")
        reasons.append("失败集中发生在 user/register，前置 did/sentinel/signup 均已通过")

    if response_cookie_names:
        reasons.append(f"响应回写 cookie={response_cookie_names}")
    if request_cookie_names:
        reasons.append(f"请求时 cookie={request_cookie_names}")

    if disposable_like:
        primary = "mailbox_domain_risk"
    elif "+" in local_part or register_domain in trusted_non_disposable_domains:
        primary = "identity_pattern_or_automation_risk"
    else:
        primary = "server_business_validation_or_risk"

    evidence = "；".join(reasons + (["已排除: " + " / ".join(exclusions)] if exclusions else []))
    tag_text = "|".join([primary] + tags)
    return tag_text, evidence


def _generate_password(length: int = 16) -> str:
    upper = random.choices(string.ascii_uppercase, k=2)
    lower = random.choices(string.ascii_lowercase, k=2)
    digits = random.choices(string.digits, k=2)
    specials = random.choices("!@#$%&*", k=2)
    rest_len = max(0, length - 8)
    pool = string.ascii_letters + string.digits + "!@#$%&*"
    rest = random.choices(pool, k=rest_len)
    chars = upper + lower + digits + specials + rest
    random.shuffle(chars)
    return "".join(chars)


def _generate_conservative_password(length: int = 12) -> str:
    """更保守的密码探针：仅 1 个特殊字符，长度更常规，用于排查 user/register 400 是否来自密码模式。"""
    length = max(int(length or 12), 10)
    upper = random.choice(string.ascii_uppercase)
    lower = random.choice(string.ascii_lowercase)
    digits = random.choices(string.digits, k=3)
    special = [random.choice("!@#$%&*")]
    rest_len = max(0, length - 5)
    rest = random.choices(string.ascii_letters + string.digits, k=rest_len)
    chars = [upper, lower] + digits + special + rest
    random.shuffle(chars)
    return "".join(chars)


def _decode_jwt_segment(seg: str) -> dict[str, Any]:
    import base64

    raw = (seg or "").strip()
    if not raw:
        return {}
    pad = "=" * ((4 - (len(raw) % 4)) % 4)
    try:
        decoded = base64.urlsafe_b64decode((raw + pad).encode("ascii"))
        return json.loads(decoded.decode("utf-8"))
    except Exception:
        return {}


def _post_with_retry(
    session: cffi_requests.Session,
    url: str,
    *,
    headers: dict[str, Any],
    data: Any = None,
    json_body: Any = None,
    proxies: Any = None,
    timeout: int = 30,
    retries: int = 2,
    retry_delay_seconds: float = 2.0,
) -> Any:
    last_error: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            if json_body is not None:
                return session.post(
                    url,
                    headers=headers,
                    json=json_body,
                    proxies=proxies,
                    verify=True,
                    timeout=timeout,
                )
            return session.post(
                url,
                headers=headers,
                data=data,
                proxies=proxies,
                verify=True,
                timeout=timeout,
            )
        except Exception as e:
            last_error = e
            if attempt >= retries:
                break
            time.sleep(max(float(retry_delay_seconds or 0), 0.0) * (attempt + 1))
    if last_error is not None:
        raise last_error
    raise RuntimeError(f"POST 请求未返回响应: {url}")


def _bootstrap_chatgpt_auth(
    session: cffi_requests.Session,
    *,
    email: str,
    did: str,
    proxies: Any,
    timeout: int,
    log_fn: Callable[[str], None],
) -> dict[str, Any]:
    result: dict[str, Any] = {"csrf": "", "signin_status": 0, "signin_url": "", "bootstrap_ok": False}
    try:
        session.get(f"{CHATGPT_APP}/", proxies=proxies, verify=True, timeout=timeout)
        csrf_resp = session.get(
            f"{CHATGPT_APP}/api/auth/csrf",
            headers={"accept": "application/json", "referer": f"{CHATGPT_APP}/"},
            proxies=proxies,
            verify=True,
            timeout=timeout,
        )
        csrf_data = csrf_resp.json() if csrf_resp.status_code == 200 else {}
        csrf_token = str((csrf_data or {}).get("csrfToken") or "").strip()
        if not csrf_token:
            csrf_cookie = str(session.cookies.get("__Host-next-auth.csrf-token") or "")
            csrf_token = csrf_cookie.split("%7C")[0] if "%7C" in csrf_cookie else csrf_cookie.split("|")[0]
        result["csrf"] = csrf_token
        log_fn(f"[诊断] 启动阶段已拿到 CSRF: {bool(csrf_token)}")

        query = urllib.parse.urlencode(
            {
                "prompt": "login",
                "ext-oai-did": did,
                "auth_session_logging_id": str(uuid.uuid4()),
                "screen_hint": "login_or_signup",
                "login_hint": email,
            }
        )
        body = urllib.parse.urlencode(
            {
                "callbackUrl": f"{CHATGPT_APP}/",
                "csrfToken": csrf_token,
                "json": "true",
            }
        )
        signin_resp = session.post(
            f"{CHATGPT_APP}/api/auth/signin/openai?{query}",
            headers={
                "accept": "application/json",
                "referer": f"{CHATGPT_APP}/",
                "origin": CHATGPT_APP,
                "content-type": "application/x-www-form-urlencoded",
                "sec-fetch-site": "same-origin",
            },
            data=body,
            proxies=proxies,
            verify=True,
            timeout=timeout,
        )
        result["signin_status"] = int(signin_resp.status_code)
        signin_json = signin_resp.json() if signin_resp.status_code == 200 else {}
        signin_url = str((signin_json or {}).get("url") or "").strip()
        result["signin_url"] = signin_url
        log_fn(f"[诊断] 启动阶段 signin/openai 状态={signin_resp.status_code} 已拿到跳转地址={bool(signin_url)}")
        if signin_url:
            try:
                before_cookie_names = sorted(list(session.cookies.keys()))
            except Exception:
                before_cookie_names = []
            final_resp = session.get(signin_url, proxies=proxies, verify=True, timeout=timeout)
            try:
                after_cookie_names = sorted(list(session.cookies.keys()))
            except Exception:
                after_cookie_names = []
            result["bootstrap_final_url"] = str(getattr(final_resp, "url", "") or "")
            result["bootstrap_status"] = int(getattr(final_resp, "status_code", 0) or 0)
            result["bootstrap_ok"] = True
            log_fn(
                "[诊断] 启动阶段最终跳转 "
                f"状态={result['bootstrap_status']} "
                f"url={result['bootstrap_final_url'][:240] or '-'} "
                f"跳转前Cookies={before_cookie_names} 跳转后Cookies={after_cookie_names}"
            )
    except Exception as exc:
        log_fn(f"[诊断] 启动阶段异常: {exc}")
    return result
    if last_error:
        raise last_error
    raise RuntimeError("Request failed without exception")


def _fetch_sentinel_minimal(
    session: cffi_requests.Session,
    device_id: str,
    *,
    proxies: Any,
    flow: str = "authorize_continue",
) -> tuple[str, str]:
    """gpt.py 风格：p 为空，取 token 组装 sentinel JSON 字符串。"""
    sen_req_body = json.dumps({"p": "", "id": device_id, "flow": flow}, separators=(",", ":"))
    sen_resp = session.post(
        OPENAI_API_ENDPOINTS["sentinel"],
        headers={
            "origin": "https://sentinel.openai.com",
            "referer": SENTINEL_FRAME_URL,
            "content-type": "text/plain;charset=UTF-8",
        },
        data=sen_req_body,
        proxies=proxies,
        verify=True,
        timeout=15,
    )
    if sen_resp.status_code != 200:
        raise RuntimeError(f"Sentinel 失败 HTTP {sen_resp.status_code}: {sen_resp.text[:200]}")
    sen_token = str(sen_resp.json().get("token") or "")
    sentinel = json.dumps(
        {"p": "", "t": "", "c": sen_token, "id": device_id, "flow": flow},
        separators=(",", ":"),
    )
    return sen_token, sentinel


def _wait_otp(
    mailbox,
    mailbox_account,
    *,
    code_pattern: str,
    log_fn: Callable[[str], None],
    per_attempt_timeout: int = 120,
    attempts: int = 5,
    resend_fn: Callable[[], None] | None = None,
    keyword: str = "",
    before_ids: set[Any] | None = None,
) -> str:
    seen: set[Any] = set(before_ids or set())
    if before_ids is not None:
        log_fn(f"协议模式2: 使用第一次发码前邮箱快照作为旧邮件基线: {len(seen)} 个历史邮件ID")
    else:
        log_fn("协议模式2: 未拿到发码前邮箱快照，本轮从空基线开始检查，避免把刚收到的验证码误标为旧邮件")

    def _refresh_seen_baseline(reason: str) -> None:
        nonlocal seen
        try:
            latest_ids = set(mailbox.get_current_ids(mailbox_account) or set())
            if latest_ids:
                seen |= latest_ids
            log_fn(f"协议模式2: 已刷新邮箱基线({reason})，当前历史邮件ID={len(seen)}")
        except Exception as refresh_exc:
            log_fn(f"协议模式2: 刷新邮箱基线失败({reason}): {refresh_exc}")

    for attempt in range(attempts):
        if attempt > 0 and resend_fn:
            _refresh_seen_baseline(f"resend-before-attempt-{attempt + 1}")
            log_fn(f"协议模式2: OTP 重试 {attempt}/{attempts - 1}，尝试重新发码...")
            try:
                resend_fn()
            except Exception as exc:
                log_fn(f"协议模式2: 重发 OTP 异常: {exc}")
            time.sleep(2)
            _refresh_seen_baseline(f"resend-after-attempt-{attempt + 1}")
        try:
            code = mailbox.wait_for_code(
                mailbox_account,
                keyword=keyword,
                timeout=per_attempt_timeout,
                before_ids=seen,
                code_pattern=code_pattern,
                log_fn=log_fn,
            )
        except TimeoutError as exc:
            log_fn(f"协议模式2: 第 {attempt + 1}/{attempts} 次等待邮箱验证码超时: {exc}")
            if keyword:
                try:
                    log_fn("协议模式2: 关键词取码超时，改用空关键词按新邮件差集兜底检查")
                    code = mailbox.wait_for_code(
                        mailbox_account,
                        keyword="",
                        timeout=min(30, per_attempt_timeout),
                        before_ids=seen,
                        code_pattern=code_pattern,
                        log_fn=log_fn,
                    )
                    if code:
                        code_text = str(code).strip()
                        log_fn(f"协议模式2: 空关键词兜底已获取邮箱验证码: {code_text}")
                        return code_text
                except Exception as fallback_exc:
                    log_fn(f"协议模式2: 空关键词兜底取码失败: {fallback_exc}")
            _refresh_seen_baseline(f"timeout-after-attempt-{attempt + 1}")
            continue
        except Exception as exc:
            log_fn(f"协议模式2: 第 {attempt + 1}/{attempts} 次等待邮箱验证码异常: {exc}")
            _refresh_seen_baseline(f"exception-after-attempt-{attempt + 1}")
            continue
        if code:
            code_text = str(code).strip()
            log_fn(f"协议模式2: 已获取邮箱验证码: {code_text}")
            return code_text
        _refresh_seen_baseline(f"empty-after-attempt-{attempt + 1}")
    return ""


def run_codex_cli_protocol_v2(
    *,
    email: str,
    password: str | None,
    mailbox,
    mailbox_account,
    provider: str = "",
    proxy_url: str | None,
    log_fn: Callable[[str], None],
    otp_code_pattern: str = r"(?<!\d)(\d{6})(?!\d)",
    extra: dict[str, Any] | None = None,
    before_ids: set[Any] | None = None,
) -> RegistrationResult:
    """
    执行与 gpt.py ``run()`` 等价的注册 + Codex token 换取流程，邮箱验证码走 any-auto-register 的 mailbox。
    """
    logs: list[str] = []
    cfg = dict(extra or {})

    def _cfg_int(*keys: str, default: int) -> int:
        for key in keys:
            value = cfg.get(key)
            if value in (None, ""):
                continue
            try:
                return int(value)
            except Exception:
                continue
        return default

    def _cfg_float(*keys: str, default: float) -> float:
        for key in keys:
            value = cfg.get(key)
            if value in (None, ""):
                continue
            try:
                return float(value)
            except Exception:
                continue
        return default

    def _cfg_str(*keys: str, default: str = "") -> str:
        for key in keys:
            value = cfg.get(key)
            if value is None:
                continue
            text = str(value).strip()
            if text:
                return text
        return default

    signup_timeout = _cfg_int("chatgpt_signup_timeout", "chatgpt_protocol_timeout", default=30)
    sentinel_timeout = _cfg_int("chatgpt_sentinel_timeout", "chatgpt_protocol_timeout", default=15)
    redirect_hops = _cfg_int("chatgpt_redirect_hops", default=15)
    otp_attempts = _cfg_int("chatgpt_otp_attempts", default=5)
    otp_timeout = _cfg_int("chatgpt_otp_timeout", default=120)
    resend_retries = _cfg_int("chatgpt_resend_retries", default=1)
    post_retries = _cfg_int("chatgpt_post_retries", default=2)
    retry_delay_seconds = _cfg_float("chatgpt_retry_delay_seconds", default=2.0)
    wait_between_redirects = _cfg_float("chatgpt_redirect_wait_seconds", default=0.5)
    otp_keyword = _cfg_str("chatgpt_otp_keyword", default="")
    ip_check_mode = _cfg_str("chatgpt_ip_check_mode", default="warn").lower()
    org_strategy = _cfg_str("chatgpt_org_select_strategy", default="first").lower()
    project_strategy = _cfg_str("chatgpt_project_select_strategy", default="first").lower()
    preferred_workspace_id = _cfg_str("chatgpt_workspace_id", "workspace_id")
    preferred_org_id = _cfg_str("chatgpt_org_id", "org_id")
    preferred_project_id = _cfg_str("chatgpt_project_id", "project_id")

    def _log(msg: str) -> None:
        logs.append(msg)
        log_fn(msg)

    proxies: Any = None
    if proxy_url:
        proxies = {"http": proxy_url, "https": proxy_url}

    provider_name = str(
        (getattr(mailbox_account, "extra", {}) or {}).get("mailbox_provider_key")
        or provider
        or getattr(getattr(mailbox_account, "provider", None), "provider_name", "")
        or ""
    )
    mailbox_email = str(getattr(mailbox_account, "email", "") or email or "")
    _log(
        "协议模式2: 启动"
        f" provider={provider_name or 'unknown'}"
        f" email={mailbox_email}"
        f" proxy={'set' if proxy_url else 'none'}"
        f" ip_check_mode={ip_check_mode}"
        f" otp_attempts={otp_attempts}"
        f" otp_timeout={otp_timeout}"
        f" post_retries={post_retries}"
    )

    otp_before_ids: set[Any] | None = set(before_ids or set()) if before_ids is not None else None
    if otp_before_ids is not None:
        _log(f"协议模式2: 复用全局发码前邮箱快照 {len(otp_before_ids)} 个历史邮件ID")
    else:
        try:
            otp_before_ids = set(mailbox.get_current_ids(mailbox_account) or set())
            _log(f"协议模式2: OpenAI 发码前邮箱快照已记录 {len(otp_before_ids)} 个历史邮件ID")
        except Exception as exc:
            _log(f"协议模式2: OpenAI 发码前邮箱快照失败，后续将降级为取码前快照: {exc}")

    from platforms.chatgpt.http_client import OpenAIHTTPClient

    if ip_check_mode not in ("skip", "off", "false", "0"):
        ip_ok, loc = OpenAIHTTPClient(proxy_url=proxy_url).check_ip_location()
        if not ip_ok:
            message = f"IP 地理位置不可用: {loc}"
            if ip_check_mode in ("strict", "hard", "require"):
                return RegistrationResult(
                    success=False,
                    email=email or "",
                    error_message=message,
                    logs=logs,
                )
            _log(f"协议模式2: IP 预检告警，继续尝试主流程 loc={loc}")
        else:
            _log(f"协议模式2: IP 检查通过 loc={loc}")
    else:
        _log("协议模式2: 已跳过 IP 地理位置预检")

    s = cffi_requests.Session(proxies=proxies, impersonate="safari")
    oauth = generate_oauth_url(
        redirect_uri=CODEX_REDIRECT_URI,
        scope=CODEX_SCOPE,
        client_id=CODEX_CLIENT_ID,
    )

    try:
        s.get(oauth.auth_url, proxies=proxies, verify=True, timeout=sentinel_timeout)
        did = s.cookies.get("oai-did")
        if not did:
            return RegistrationResult(success=False, email=email, error_message="未获取 oai-did", logs=logs)
        _log(f"协议模式2: device_id={did[:16]}...")

        bootstrap_enabled = _cfg_str("chatgpt_bootstrap_auth", default="true").lower() not in {"0", "false", "no", "off", "否"}
        if bootstrap_enabled:
            bootstrap = _bootstrap_chatgpt_auth(
                s,
                email=email,
                did=did,
                proxies=proxies,
                timeout=signup_timeout,
                log_fn=_log,
            )
            _log(
                "[诊断] 启动阶段汇总 "
                f"成功={bootstrap.get('bootstrap_ok')} 已拿到CSRF={bool(bootstrap.get('csrf'))} "
                f"signin状态={bootstrap.get('signin_status')}"
            )

        _, sentinel = _fetch_sentinel_minimal(s, did, proxies=proxies, flow="authorize_continue")

        signup_body = json.dumps(
            {"username": {"value": email, "kind": "email"}, "screen_hint": "signup"},
            ensure_ascii=False,
        )
        signup_resp = s.post(
            OPENAI_API_ENDPOINTS["signup"],
            headers={
                "referer": "https://auth.openai.com/create-account",
                "accept": "application/json",
                "content-type": "application/json",
                "openai-sentinel-token": sentinel,
            },
            data=signup_body,
            proxies=proxies,
            verify=True,
            timeout=signup_timeout,
        )
        _log(f"协议模式2: authorize/continue -> {signup_resp.status_code}")
        try:
            signup_json = signup_resp.json()
        except Exception:
            signup_json = {}
        signup_continue = str(signup_json.get("continue_url") or "")
        signup_page = str((signup_json.get("page") or {}).get("type") or "")
        signup_method = str(signup_json.get("method") or "")
        _log(f"[诊断] 注册状态 page={signup_page or '-'} continue_url={signup_continue or '-'} method={signup_method or '-'}")
        if signup_json:
            _log(f"[诊断] 注册响应字段={sorted(list(signup_json.keys()))}")
            _log(f"[诊断] 注册响应JSON={json.dumps(signup_json, ensure_ascii=False)[:800]}")
        else:
            _log(f"[诊断] 注册原始响应={signup_resp.text[:500]}")
        if signup_resp.status_code == 403:
            return RegistrationResult(
                success=False,
                email=email,
                error_message="authorize/continue 返回 403（可稍后重试或更换代理）",
                logs=logs,
            )
        if signup_resp.status_code != 200:
            return RegistrationResult(
                success=False,
                email=email,
                error_message=f"authorize/continue 失败: {signup_resp.text[:300]}",
                logs=logs,
            )

        pwd_plain = _generate_password()
        register_continue = ""
        register_page = ""
        need_otp = signup_page in {"email_otp_send", "email_otp_verification"}
        passwordless_signup = signup_page == "email_otp_verification" and (
            str(((signup_json.get("page") or {}).get("payload") or {}).get("email_verification_mode") or "").strip().lower()
            == "passwordless_signup"
        )

        if need_otp:
            register_continue = signup_continue
            register_page = signup_page

        if passwordless_signup:
            _log("[诊断] 检测到 passwordless_signup / email_otp_verification，跳过 user/register，直接进入 OTP 流程")
            _log(f"[诊断] passwordless OTP continue_url={register_continue or '-'}")
        else:
            register_body = json.dumps({"password": pwd_plain, "username": email}, ensure_ascii=False)

            # --- 诊断代码注入 开始 ---
            register_domain = _email_domain(email)
            local_part = str(email or "").split("@", 1)[0].strip().lower() if "@" in str(email or "") else ""
            disposable_like = _looks_like_disposable_domain(register_domain)
            trusted_non_disposable_domains = {
                "outlook.com", "hotmail.com", "live.com", "gmail.com", "yahoo.com", "icloud.com", "aol.com"
            }
            _log("\n[诊断] 准备请求 user/register")
            _log(f"[诊断] URL: {OPENAI_API_ENDPOINTS['register']}")
            _log(f"[诊断] Headers: {{'referer': '...', 'accept': '...', 'content-type': '...', 'openai-sentinel-token': '{_mask_header_value(sentinel)}'}}")
            _log(f"[诊断] Body: {register_body}")
            _log(
                f"[诊断] Context: email_domain={register_domain or '-'} "
                f"disposable_like={disposable_like} "
                f"local_has_plus={'+' in local_part} "
                f"did_present={bool(s.cookies.get('oai-did'))} "
                f"cookie_names={sorted(list(s.cookies.keys()))}"
            )
            # --- 诊断代码注入 结束 ---

            register_flow = signup_page or "authorize_continue"
            try:
                _, register_sentinel = _fetch_sentinel_minimal(s, did, proxies=proxies, flow=register_flow)
            except Exception:
                register_sentinel = sentinel
            _log(f"[诊断] register_flow={register_flow} register_sentinel_source={'signup_page' if register_sentinel != sentinel else 'authorize_continue_fallback'}")

            pwd_resp = s.post(
                OPENAI_API_ENDPOINTS["register"],
                headers={
                    "referer": "https://auth.openai.com/create-account/password",
                    "accept": "application/json",
                    "content-type": "application/json",
                    "openai-sentinel-token": register_sentinel,
                },
                data=register_body,
                proxies=proxies,
                verify=True,
                timeout=signup_timeout,
            )
            _log(f"协议模式2: user/register -> {pwd_resp.status_code}")

            # --- 诊断代码注入 开始 ---
            _log(f"[诊断] 响应 Body: {pwd_resp.text}")
            try:
                resp_headers = {k: v for k, v in pwd_resp.headers.items() if str(k).lower() in {
                    'content-type', 'cf-ray', 'x-request-id', 'openai-processing-ms', 'server', 'set-cookie'
                }}
            except Exception:
                resp_headers = {}
            response_cookie_names = _response_cookie_names(pwd_resp)
            processing_ms = str(resp_headers.get('openai-processing-ms') or '')
            x_request_id = str(resp_headers.get('x-request-id') or '')
            _log(f"[诊断] 响应 Headers: {resp_headers}")
            _log(f"[诊断] 响应 CookieNames: {response_cookie_names}")
            # --- 诊断代码注入 结束 ---

            if pwd_resp.status_code != 200:
                diag_reason = 'register_request_rejected'
                diag_evidence = ''
                probe_note = ''
                if pwd_resp.status_code == 400:
                    diag_reason, diag_evidence = _build_register_failure_evidence(
                        status_code=pwd_resp.status_code,
                        body_text=pwd_resp.text,
                        register_domain=register_domain,
                        local_part=local_part,
                        disposable_like=disposable_like,
                        response_cookie_names=response_cookie_names,
                        request_cookie_names=sorted(list(s.cookies.keys())),
                        did_present=bool(s.cookies.get('oai-did')),
                        signup_status=signup_resp.status_code,
                        processing_ms=processing_ms,
                        x_request_id=x_request_id,
                    )
                    password_probe_enabled = _cfg_str("chatgpt_register_password_probe", default="true").lower() not in {"0", "false", "no", "off", "否"}
                    if password_probe_enabled:
                        probe_password = _generate_conservative_password(_cfg_int("chatgpt_register_probe_password_length", default=12))
                        probe_body = json.dumps({"password": probe_password, "username": email}, ensure_ascii=False)
                        _log(f"[诊断] password_probe=conservative len={len(probe_password)} body={probe_body}")
                        try:
                            probe_flow = signup_page or "authorize_continue"
                            _, probe_sentinel = _fetch_sentinel_minimal(s, did, proxies=proxies, flow=probe_flow)
                            probe_resp = s.post(
                                OPENAI_API_ENDPOINTS["register"],
                                headers={
                                    "referer": "https://auth.openai.com/create-account/password",
                                    "accept": "application/json",
                                    "content-type": "application/json",
                                    "openai-sentinel-token": probe_sentinel,
                                },
                                data=probe_body,
                                proxies=proxies,
                                verify=True,
                                timeout=signup_timeout,
                            )
                            _log(f"[诊断] password_probe_status={probe_resp.status_code}")
                            _log(f"[诊断] password_probe_body={probe_resp.text[:400]}")
                            if probe_resp.status_code == 200:
                                probe_note = "|password_probe_fixed"
                                diag_evidence = (diag_evidence + "；保守密码探针成功，说明原始密码模式/复杂度更可疑").strip("；")
                                pwd_resp = probe_resp
                                pwd_plain = probe_password
                            else:
                                probe_note = f"|password_probe_same_reject:{probe_resp.status_code}"
                                diag_evidence = (diag_evidence + f"；保守密码探针仍失败({probe_resp.status_code})，密码模式不是唯一主因").strip("；")
                        except Exception as probe_exc:
                            probe_note = "|password_probe_error"
                            diag_evidence = (diag_evidence + f"；保守密码探针异常: {probe_exc}").strip("；")
                if pwd_resp.status_code != 200:
                    diag_reason = f"{diag_reason}{probe_note}"
                    _log(f"[诊断] FailureTags: {diag_reason}")
                    if diag_evidence:
                        _log(f"[诊断] FailureEvidence: {diag_evidence}")
                    return RegistrationResult(
                        success=False,
                        email=email,
                        password=pwd_plain,
                        error_message=(
                            f"注册密码失败[{diag_reason}]"
                            + (f" evidence={diag_evidence}" if diag_evidence else "")
                            + f": {pwd_resp.text[:400]}"
                        ),
                        logs=logs,
                    )
                _log("[诊断] 初始 register 失败，但保守密码探针成功，继续沿探针密码推进后续流程")

            try:
                register_json = pwd_resp.json()
            except Exception:
                register_json = {}
            register_continue = str(register_json.get("continue_url") or "")
            register_page = str((register_json.get("page") or {}).get("type") or "")

            need_otp = "email-verification" in register_continue or "verify" in register_continue
            if not need_otp and register_page:
                need_otp = "verification" in register_page or "otp" in register_page

        if need_otp:

            def _send_otp():
                if register_continue:
                    otp_send_url = register_continue
                    if not otp_send_url.startswith("http"):
                        otp_send_url = f"{OPENAI_AUTH}{otp_send_url}"
                    otp_referer = "https://auth.openai.com/email-verification" if "email-verification" in otp_send_url else "https://auth.openai.com/create-account/password"
                    _log(f"[诊断] 准备触发 OTP 发送/推进: url={otp_send_url} referer={otp_referer} method={signup_method or '-'} page={register_page or '-'}")
                    if register_page == "email_otp_verification" and signup_method.upper() == "GET":
                        page_resp = s.get(
                            otp_send_url,
                            headers={
                                "referer": otp_referer,
                                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                            },
                            proxies=proxies,
                            verify=True,
                            timeout=signup_timeout,
                        )
                        _log(
                            f"[诊断] OTP 验证页确认响应: status={page_resp.status_code} "
                            f"url={getattr(page_resp, 'url', otp_send_url)}"
                        )
                        _log("[诊断] 注意: email_otp_verification + GET 只能确认进入验证码页，不等价于服务端明确返回“已发送邮件”")
                        if page_resp.status_code >= 400:
                            raise RuntimeError(
                                f"OTP 验证页确认失败: HTTP {page_resp.status_code} {page_resp.text[:300]}"
                            )
                        explicit_send_resp = s.get(
                            OPENAI_API_ENDPOINTS["send_otp"],
                            headers={
                                "referer": "https://auth.openai.com/create-account/password",
                                "accept": "application/json, text/plain, */*",
                                "sec-fetch-site": "same-origin",
                                "sec-fetch-mode": "cors",
                                "sec-fetch-dest": "empty",
                                "accept-language": "en-US,en;q=0.9",
                            },
                            proxies=proxies,
                            verify=True,
                            timeout=signup_timeout,
                        )
                        _log(
                            f"[诊断] passwordless 显式 OTP send API 响应: "
                            f"status={explicit_send_resp.status_code} body={explicit_send_resp.text[:300]}"
                        )
                        if explicit_send_resp.status_code >= 400:
                            raise RuntimeError(
                                f"passwordless 显式 OTP send API 失败: HTTP {explicit_send_resp.status_code} "
                                f"{explicit_send_resp.text[:300]}"
                            )
                        return

                    if register_page == "email_otp_send":
                        otp_send_resp = s.get(
                            OPENAI_API_ENDPOINTS["send_otp"],
                            headers={
                                "referer": "https://auth.openai.com/create-account/password",
                                "accept": "application/json, text/plain, */*",
                                "sec-fetch-site": "same-origin",
                                "sec-fetch-mode": "cors",
                                "sec-fetch-dest": "empty",
                                "accept-language": "en-US,en;q=0.9",
                            },
                            proxies=proxies,
                            verify=True,
                            timeout=signup_timeout,
                        )
                        _log(
                            f"[诊断] OTP send API 响应: status={otp_send_resp.status_code} "
                            f"body={otp_send_resp.text[:300]}"
                        )
                        if otp_send_resp.status_code >= 400:
                            raise RuntimeError(
                                f"OTP send API 失败: HTTP {otp_send_resp.status_code} {otp_send_resp.text[:300]}"
                            )
                        return

                    otp_send_resp = _post_with_retry(
                        s,
                        otp_send_url,
                        headers={
                            "referer": otp_referer,
                            "accept": "application/json",
                            "content-type": "application/json",
                            "openai-sentinel-token": sentinel,
                        },
                        json_body={},
                        proxies=proxies,
                        timeout=signup_timeout,
                        retries=post_retries,
                        retry_delay_seconds=retry_delay_seconds,
                    )
                    if otp_send_resp is None:
                        raise RuntimeError("OTP 发码接口未返回响应")
                    _log(
                        f"[诊断] OTP 发送/推进响应: status={otp_send_resp.status_code} "
                        f"body={otp_send_resp.text[:300]}"
                    )
                    if otp_send_resp.status_code >= 400:
                        raise RuntimeError(
                            f"OTP 发码接口失败: HTTP {otp_send_resp.status_code} {otp_send_resp.text[:300]}"
                        )
                else:
                    _log("[诊断] 当前 OTP 分支没有 continue_url，无法主动触发发送验证码")

            _send_otp()

            def _resend():
                resend_resp = _post_with_retry(
                    s,
                    f"{OPENAI_AUTH}/api/accounts/email-otp/resend",
                    headers={
                        "openai-sentinel-token": sentinel,
                        "content-type": "application/json",
                    },
                    json_body={},
                    proxies=proxies,
                    timeout=sentinel_timeout,
                    retries=resend_retries,
                    retry_delay_seconds=retry_delay_seconds,
                )
                if resend_resp is None:
                    raise RuntimeError("OTP 重发接口未返回响应")
                _log(
                    f"[诊断] OTP 重发响应: status={resend_resp.status_code} "
                    f"body={resend_resp.text[:300]}"
                )
                if resend_resp.status_code >= 400:
                    raise RuntimeError(
                        f"OTP 重发接口失败: HTTP {resend_resp.status_code} {resend_resp.text[:300]}"
                    )

            code = _wait_otp(
                mailbox,
                mailbox_account,
                code_pattern=otp_code_pattern,
                log_fn=_log,
                per_attempt_timeout=otp_timeout,
                attempts=otp_attempts,
                resend_fn=_resend,
                keyword=otp_keyword,
                before_ids=otp_before_ids,
            )
            if not code:
                return RegistrationResult(
                    success=False,
                    email=email,
                    password=pwd_plain,
                    error_message="未收到邮箱验证码",
                    logs=logs,
                )

            otp_validate_headers = {
                "referer": "https://auth.openai.com/email-verification",
                "accept": "application/json",
                "content-type": "application/json",
                "origin": "https://auth.openai.com",
                "sec-fetch-site": "same-origin",
                **_generate_datadog_trace_headers(),
            }
            if did:
                otp_validate_headers["oai-device-id"] = did
            try:
                _, otp_validate_sentinel = _fetch_sentinel_minimal(
                    s,
                    did,
                    proxies=proxies,
                    flow="email_otp_validate",
                )
            except Exception:
                otp_validate_sentinel = sentinel
            if otp_validate_sentinel:
                otp_validate_headers["openai-sentinel-token"] = otp_validate_sentinel
                _log("[诊断] OTP 校验 Sentinel 已刷新 flow=email_otp_validate")

            _log(f"协议模式2: 即将提交验证码: {code}")
            val_resp = _post_with_retry(
                s,
                OPENAI_API_ENDPOINTS["validate_otp"],
                headers=otp_validate_headers,
                json_body={"code": code},
                proxies=proxies,
                timeout=signup_timeout,
                retries=post_retries,
                retry_delay_seconds=retry_delay_seconds,
            )
            _log(f"协议模式2: validate_otp -> {val_resp.status_code}")
            if val_resp.status_code != 200:
                body_text = val_resp.text[:800]
                lower_body = body_text.lower()
                if val_resp.status_code == 409 and ("invalid_state" in lower_body or "session is no longer valid" in lower_body):
                    _log("[根因] 验证码已收到并提交，但 auth 会话状态已失效: validate_otp 返回 409 invalid_state")
                    error_message = f"验证码提交后会话失效: validate_otp HTTP 409 {body_text[:300]}"
                else:
                    error_message = f"验证码校验失败: HTTP {val_resp.status_code} {body_text[:300]}"
                return RegistrationResult(
                    success=False,
                    email=email,
                    password=pwd_plain,
                    error_message=error_message,
                    logs=logs,
                )

            otp_continue_url = ""
            otp_page_type = ""
            try:
                otp_json = val_resp.json()
            except Exception:
                otp_json = {}
            otp_continue_url = str(otp_json.get("continue_url") or "")
            otp_page_type = str((otp_json.get("page") or {}).get("type") or "")
            _log(f"[诊断] OTP 校验成功后 page_type={otp_page_type or '-'} continue_url={otp_continue_url or '-'}")

            try:
                dump_resp = s.get(
                    f"{OPENAI_AUTH}/api/accounts/client_auth_session_dump",
                    headers={
                        "referer": "https://auth.openai.com/email-verification",
                        "accept": "application/json",
                    },
                    proxies=proxies,
                    verify=True,
                    timeout=signup_timeout,
                )
                _log(f"[诊断] client_auth_session_dump -> {dump_resp.status_code}")
                if dump_resp.status_code != 200:
                    _log(f"[诊断] client_auth_session_dump 响应: {dump_resp.text[:300]}")
            except Exception as e:
                _log(f"[诊断] client_auth_session_dump 异常: {e}")

        user_info = generate_random_user_info()
        create_headers = {
            "referer": "https://auth.openai.com/about-you",
            "accept": "application/json",
            "content-type": "application/json",
            "origin": "https://auth.openai.com",
            "sec-fetch-site": "same-origin",
            **_generate_datadog_trace_headers(),
        }
        if did:
            create_headers["oai-device-id"] = did
        try:
            _, create_sentinel = _fetch_sentinel_minimal(s, did, proxies=proxies, flow="oauth_create_account")
        except Exception:
            create_sentinel = ""
        if create_sentinel:
            create_headers["openai-sentinel-token"] = create_sentinel
            _log("[诊断] create_account Sentinel 已获取 flow=oauth_create_account")
        create_resp = _post_with_retry(
            s,
            OPENAI_API_ENDPOINTS["create_account"],
            headers=create_headers,
            json_body=user_info,
            proxies=proxies,
            timeout=signup_timeout,
            retries=post_retries,
            retry_delay_seconds=retry_delay_seconds,
        )
        _log(f"协议模式2: create_account -> {create_resp.status_code}")
        if create_resp.status_code != 200:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message=f"create_account 失败: {create_resp.text[:300]}",
                logs=logs,
            )

        # ── 静默重登录 + workspace + 回调链（与 gpt.py 一致）──
        s.cookies.clear()
        oauth2 = generate_oauth_url(
            redirect_uri=CODEX_REDIRECT_URI,
            scope=CODEX_SCOPE,
            client_id=CODEX_CLIENT_ID,
        )
        s.get(oauth2.auth_url, proxies=proxies, verify=True, timeout=sentinel_timeout)
        new_did = s.cookies.get("oai-did") or did
        _, sentinel2 = _fetch_sentinel_minimal(s, new_did, proxies=proxies, flow="authorize_continue")

        s.post(
            OPENAI_API_ENDPOINTS["signup"],
            headers={
                "openai-sentinel-token": sentinel2,
                "content-type": "application/json",
            },
            data=json.dumps({"username": {"value": email, "kind": "email"}, "screen_hint": "login"}),
            proxies=proxies,
            verify=True,
            timeout=signup_timeout,
        )

        pwd_login = _post_with_retry(
            s,
            f"{OPENAI_AUTH}/api/accounts/password/verify",
            headers={
                "openai-sentinel-token": sentinel2,
                "content-type": "application/json",
            },
            json_body={"password": pwd_plain},
            proxies=proxies,
            timeout=signup_timeout,
            retries=post_retries,
            retry_delay_seconds=retry_delay_seconds,
        )
        _log(f"协议模式2: password/verify -> {pwd_login.status_code}")

        if pwd_login.status_code == 200:
            try:
                pwd_json = pwd_login.json()
                pwd_page = str((pwd_json.get("page") or {}).get("type") or "")
                cont = str(pwd_json.get("continue_url") or "")
                if "otp" in pwd_page or "verify" in cont:

                    def _resend2():
                        _post_with_retry(
                            s,
                            f"{OPENAI_AUTH}/api/accounts/email-otp/resend",
                            headers={
                                "openai-sentinel-token": sentinel2,
                                "content-type": "application/json",
                            },
                            json_body={},
                            proxies=proxies,
                            timeout=sentinel_timeout,
                            retries=resend_retries,
                            retry_delay_seconds=retry_delay_seconds,
                        )

                    code2 = _wait_otp(
                        mailbox,
                        mailbox_account,
                        code_pattern=otp_code_pattern,
                        log_fn=_log,
                        per_attempt_timeout=otp_timeout,
                        attempts=otp_attempts,
                        resend_fn=_resend2,
                        keyword=otp_keyword,
                    )
                    if not code2:
                        return RegistrationResult(
                            success=False,
                            email=email,
                            password=pwd_plain,
                            error_message="二次验证码获取失败",
                            logs=logs,
                        )
                    r2 = _post_with_retry(
                        s,
                        OPENAI_API_ENDPOINTS["validate_otp"],
                        headers={
                            "openai-sentinel-token": sentinel2,
                            "content-type": "application/json",
                        },
                        json_body={"code": code2},
                        proxies=proxies,
                        timeout=signup_timeout,
                        retries=post_retries,
                        retry_delay_seconds=retry_delay_seconds,
                    )
                    if r2.status_code != 200:
                        return RegistrationResult(
                            success=False,
                            email=email,
                            password=pwd_plain,
                            error_message=f"二次 OTP 校验失败: {r2.text[:300]}",
                            logs=logs,
                        )
            except Exception as exc:
                _log(f"协议模式2: 二次 OTP 分支异常: {exc}")

        auth_cookie = s.cookies.get("oai-client-auth-session")
        if not auth_cookie:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message="重登录后缺少 oai-client-auth-session",
                logs=logs,
            )

        raw_val = auth_cookie.strip()
        try:
            decoded_val = urllib.parse.unquote(raw_val)
            if decoded_val != raw_val:
                raw_val = decoded_val
        except Exception:
            pass

        auth_json: dict[str, Any] = {}
        for part in raw_val.split("."):
            decoded = _decode_jwt_segment(part)
            if isinstance(decoded, dict) and "workspaces" in decoded:
                auth_json = decoded
                break

        workspaces = auth_json.get("workspaces") or []
        if not workspaces:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message="授权 Cookie 中缺少 workspaces",
                logs=logs,
            )
        workspace_id = ""
        if preferred_workspace_id:
            for workspace in workspaces:
                if str((workspace or {}).get("id") or "").strip() == preferred_workspace_id:
                    workspace_id = preferred_workspace_id
                    break
        if not workspace_id:
            workspace_id = str((workspaces[0] or {}).get("id") or "").strip()
        if not workspace_id:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message="无法解析 workspace_id",
                logs=logs,
            )

        _log(f"协议模式2: 选择 workspace_id={workspace_id}")
        sel = _post_with_retry(
            s,
            OPENAI_API_ENDPOINTS["select_workspace"],
            headers={
                "referer": "https://auth.openai.com/sign-in-with-chatgpt/codex/consent",
                "content-type": "application/json",
            },
            data=json.dumps({"workspace_id": workspace_id}),
            proxies=proxies,
            timeout=signup_timeout,
            retries=post_retries,
            retry_delay_seconds=retry_delay_seconds,
        )
        if sel.status_code != 200:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message=f"workspace/select 失败: {sel.text[:300]}",
                logs=logs,
            )
        continue_url = str((sel.json() or {}).get("continue_url") or "").strip()
        if not continue_url:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message="workspace/select 无 continue_url",
                logs=logs,
            )

        try:
            select_data = sel.json()
            orgs = (select_data.get("data") or {}).get("orgs") or []
            if orgs:
                selected_org = None
                if preferred_org_id:
                    for org in orgs:
                        if str((org or {}).get("id") or "").strip() == preferred_org_id:
                            selected_org = org
                            break
                if selected_org is None:
                    selected_org = orgs[-1] if org_strategy == "last" else orgs[0]
                org_id = str((selected_org or {}).get("id") or "").strip()
                if org_id:
                    org_body: dict[str, str] = {"org_id": org_id}
                    projects = (selected_org or {}).get("projects") or []
                    selected_project_id = ""
                    if preferred_project_id:
                        for project in projects:
                            if str((project or {}).get("id") or "").strip() == preferred_project_id:
                                selected_project_id = preferred_project_id
                                break
                    if not selected_project_id and projects:
                        project_entry = projects[-1] if project_strategy == "last" else projects[0]
                        selected_project_id = str((project_entry or {}).get("id") or "").strip()
                    if selected_project_id:
                        org_body["project_id"] = selected_project_id
                    _log(f"协议模式2: 选择组织 org_id={org_id} project_id={selected_project_id or '-'}")
                    org_resp = _post_with_retry(
                        s,
                        f"{OPENAI_AUTH}/api/accounts/organization/select",
                        headers={
                            "content-type": "application/json",
                            "openai-sentinel-token": sentinel2,
                        },
                        json_body=org_body,
                        proxies=proxies,
                        timeout=signup_timeout,
                        retries=post_retries,
                        retry_delay_seconds=retry_delay_seconds,
                    )
                    if org_resp.status_code in (301, 302, 303, 307, 308):
                        continue_url = org_resp.headers.get("Location", continue_url)
                    elif org_resp.status_code == 200:
                        try:
                            continue_url = org_resp.json().get("continue_url", continue_url)
                        except Exception:
                            pass
        except Exception as exc:
            _log(f"协议模式2: 组织选择(非致命): {exc}")

        current_url = continue_url
        callback_with_code: Optional[str] = None
        for _ in range(max(1, redirect_hops)):
            final_resp = s.get(
                current_url,
                allow_redirects=False,
                proxies=proxies,
                verify=True,
                timeout=sentinel_timeout,
            )
            if final_resp.status_code in (301, 302, 303, 307, 308):
                next_url = urllib.parse.urljoin(current_url, final_resp.headers.get("Location") or "")
            elif final_resp.status_code == 200:
                if "consent_challenge=" in current_url:
                    c_resp = s.post(
                        current_url,
                        data={"action": "accept"},
                        allow_redirects=False,
                        proxies=proxies,
                        verify=True,
                        timeout=sentinel_timeout,
                    )
                    next_url = (
                        urllib.parse.urljoin(current_url, c_resp.headers.get("Location") or "")
                        if c_resp.status_code in (301, 302, 303, 307, 308)
                        else ""
                    )
                else:
                    meta_match = re.search(
                        r'content=["\']?\d+;\s*url=([^"\'>\s]+)',
                        final_resp.text,
                        re.IGNORECASE,
                    )
                    next_url = urllib.parse.urljoin(current_url, meta_match.group(1)) if meta_match else ""
                if not next_url:
                    break
            else:
                break

            if "code=" in next_url and "state=" in next_url:
                callback_with_code = next_url
                break
            current_url = next_url
            time.sleep(max(wait_between_redirects, 0.0))

        if not callback_with_code:
            return RegistrationResult(
                success=False,
                email=email,
                password=pwd_plain,
                error_message="未在重定向链中捕获含 code/state 的回调 URL",
                logs=logs,
            )

        token_json_str = submit_callback_url(
            callback_url=callback_with_code,
            expected_state=oauth2.state,
            code_verifier=oauth2.code_verifier,
            redirect_uri=CODEX_REDIRECT_URI,
            client_id=CODEX_CLIENT_ID,
            proxy_url=proxy_url,
        )
        tok = json.loads(token_json_str)

        return RegistrationResult(
            success=True,
            email=tok.get("email") or email,
            password=pwd_plain,
            account_id=tok.get("account_id", ""),
            workspace_id=workspace_id,
            access_token=tok.get("access_token", ""),
            refresh_token=tok.get("refresh_token", ""),
            id_token=tok.get("id_token", ""),
            session_token="",
            logs=logs,
            metadata={"protocol_mode": "2", "codex_token_type": tok.get("type", "codex")},
        )

    except Exception as exc:
        logger.exception("协议模式2 注册异常")
        return RegistrationResult(
            success=False,
            email=email,
            error_message=str(exc),
            logs=logs,
        )
