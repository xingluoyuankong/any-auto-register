"""Windsurf 注册与账号状态请求封装。

HAR 里 Windsurf 网站主要使用两类接口：
  1. /_devin-auth/* JSON 接口完成邮箱验证码注册/登录
  2. /_backend/exa.* application/proto 接口查询用户、套餐与额度

这里不依赖完整 protobuf 生成代码，只实现当前自动化需要的轻量
protobuf wire 编解码。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import os
from typing import Any, Callable
from urllib.parse import quote
import time
import random

import requests

# ★ 修复 Windows curl_cffi TLS 错误: 尝试导入 curl_cffi，失败则回退到标准 requests
try:
    from curl_cffi import requests as curl_requests
    USE_CURL_CFFI = True
except Exception as e:
    print(f"[警告] curl_cffi 导入失败 ({e})，将使用标准 requests 库")
    curl_requests = requests
    USE_CURL_CFFI = False


WINDSURF_BASE = "https://windsurf.com"
SEAT_SERVICE = "/_backend/exa.seat_management_pb.SeatManagementService"
WINDSURF_TURNSTILE_SITEKEY = "0x4AAAAAAA447Bur1xJStKg5"
UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/147.0.0.0 Safari/537.36"
)

# ★ 错峰延迟函数：每个请求独立随机延迟，避免同时轰炸服务器，但不限制总并发
def _staggered_delay(min_delay: float = 0.05, max_delay: float = 0.3):
    """随机延迟，错峰发送请求，不影响总并发能力"""
    time.sleep(random.uniform(min_delay, max_delay))


def _mask_token(value: str) -> str:
    token = str(value or "").strip()
    if not token:
        return "<empty>"
    if len(token) <= 12:
        return token
    return f"{token[:6]}...{token[-4:]}(len={len(token)})"


def _diag_auth_snapshot(*, method: str, account_id: str = "", org_id: str = "", session_token: str = "", auth1_token: str = "") -> str:
    return (
        f"method={method} pid={os.getpid()} file={__file__} "
        f"account_id={_mask_token(account_id)} org_id={_mask_token(org_id)} "
        f"session={_mask_token(session_token)} auth1={_mask_token(auth1_token)}"
    )


def _short_dict(data: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in keys:
        value = data.get(key)
        if value in (None, "", [], {}):
            continue
        if "token" in key:
            result[key] = _mask_token(str(value))
        else:
            result[key] = value
    return result


def _proto_bytes_preview(content: bytes, *, size: int = 24) -> str:
    sample = bytes(content or b"")[:size]
    if not sample:
        return "<empty>"
    return sample.hex()


def _format_proto_response_summary(method: str, content: bytes) -> str:
    payload = bytes(content or b"")
    try:
        if method == "WindsurfPostAuth":
            parsed = parse_post_auth_response(payload)
            return f"proto parsed={_short_dict(parsed, ('session_token', 'auth_token', 'account_id', 'org_id'))}"
        if method == "GetCurrentUser":
            parsed = parse_current_user_response(payload)
            user = dict(parsed.get("user") or {})
            team = dict(parsed.get("team") or {})
            plan = dict(parsed.get("plan") or {})
            summary = {
                "email": user.get("email", ""),
                "user_id": user.get("user_id", ""),
                "team_id": team.get("team_id", ""),
                "plan_name": plan.get("plan_name", ""),
                "plan_state": plan.get("plan_state", ""),
            }
            return f"proto parsed={_short_dict(summary, ('email', 'user_id', 'team_id', 'plan_name', 'plan_state'))}"
        if method == "GetPlanStatus":
            parsed = parse_plan_status_response(payload)
            plan = dict(parsed.get("plan") or {})
            summary = {
                "plan_name": plan.get("plan_name", ""),
                "plan_state": plan.get("plan_state", ""),
                "prompt_remaining_percent": parsed.get("prompt_remaining_percent"),
                "flow_action_remaining_percent": parsed.get("flow_action_remaining_percent"),
                "prompt_credits_limit": parsed.get("prompt_credits_limit"),
                "flow_action_credits_limit": parsed.get("flow_action_credits_limit"),
            }
            return f"proto parsed={_short_dict(summary, ('plan_name', 'plan_state', 'prompt_remaining_percent', 'flow_action_remaining_percent', 'prompt_credits_limit', 'flow_action_credits_limit'))}"
        if method == "GetStripeSubscriptionState":
            parsed = parse_stripe_subscription_state(payload)
            return f"proto parsed={_short_dict(parsed, ('email', 'period_start', 'period_end', 'plan_code'))}"
        if method == "CheckProTrialEligibility":
            fields = parse_proto(payload)
            return f"proto parsed={{'trial_eligible': {bool(_first_int(fields, 1))}}}"
        if method == "SubscribeToPlan":
            parsed = parse_subscribe_to_plan_response(payload)
            return f"proto parsed={_short_dict(parsed, ('checkout_url',))}"
    except Exception as exc:
        return f"proto bytes={len(payload)} hex={_proto_bytes_preview(payload)} parse_error={exc}"
    return f"proto bytes={len(payload)} hex={_proto_bytes_preview(payload)}"


def _normalize_proto_error(method: str, response_text: str) -> str:
    text = str(response_text or "")
    if method == "SubscribeToPlan" and "failed_precondition" in text and "not eligible for a pro trial" in text:
        return (
            "SubscribeToPlan 失败：当前账号不符合 Windsurf Pro Trial 资格，"
            "这是服务端资格校验直接拒绝，不是本地鉴权或验证码链路故障。"
            f" 原始响应: {text[:200]}"
        )
    return f"{method} 失败: {text[:200]}"


def _as_text(value: Any) -> str:
    return str(value or "").strip()


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except Exception:
        return 0


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _encode_varint(value: int) -> bytes:
    value = int(value)
    out = bytearray()
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value & 0x7F)
    return bytes(out)


def _encode_key(field: int, wire_type: int) -> bytes:
    return _encode_varint((field << 3) | wire_type)


def _field_varint(field: int, value: int | bool) -> bytes:
    return _encode_key(field, 0) + _encode_varint(1 if value is True else int(value))


def _field_bytes(field: int, value: bytes) -> bytes:
    return _encode_key(field, 2) + _encode_varint(len(value)) + value


def _field_string(field: int, value: str) -> bytes:
    return _field_bytes(field, value.encode("utf-8"))


def _read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    result = 0
    shift = 0
    while pos < len(buf):
        item = buf[pos]
        pos += 1
        result |= (item & 0x7F) << shift
        if not item & 0x80:
            return result, pos
        shift += 7
    raise ValueError("truncated protobuf varint")


@dataclass(slots=True)
class ProtoField:
    number: int
    wire_type: int
    value: int | bytes

    def as_text(self) -> str:
        if not isinstance(self.value, bytes):
            return ""
        try:
            return self.value.decode("utf-8")
        except UnicodeDecodeError:
            return ""

    def as_message(self) -> list["ProtoField"]:
        if not isinstance(self.value, bytes):
            return []
        try:
            return parse_proto(self.value)
        except Exception:
            return []


def parse_proto(buf: bytes) -> list[ProtoField]:
    fields: list[ProtoField] = []
    pos = 0
    while pos < len(buf):
        key, pos = _read_varint(buf, pos)
        number = key >> 3
        wire_type = key & 0x07
        if wire_type == 0:
            value, pos = _read_varint(buf, pos)
        elif wire_type == 1:
            value = buf[pos:pos + 8]
            pos += 8
        elif wire_type == 2:
            length, pos = _read_varint(buf, pos)
            value = buf[pos:pos + length]
            pos += length
        elif wire_type == 5:
            value = buf[pos:pos + 4]
            pos += 4
        else:
            raise ValueError(f"unsupported protobuf wire type: {wire_type}")
        fields.append(ProtoField(number=number, wire_type=wire_type, value=value))
    return fields


def _first(fields: list[ProtoField], number: int) -> ProtoField | None:
    for item in fields:
        if item.number == number:
            return item
    return None


def _first_text(fields: list[ProtoField], number: int) -> str:
    item = _first(fields, number)
    return item.as_text() if item else ""


def _first_int(fields: list[ProtoField], number: int) -> int:
    item = _first(fields, number)
    return int(item.value) if item and isinstance(item.value, int) else 0


def _first_msg(fields: list[ProtoField], number: int) -> list[ProtoField]:
    item = _first(fields, number)
    return item.as_message() if item else []


def _parse_timestamp_message(fields: list[ProtoField], number: int) -> int:
    item = _first(fields, number)
    if not item:
        return 0
    nested = item.as_message()
    if nested:
        return _first_int(nested, 1)
    return int(item.value) if isinstance(item.value, int) else 0


def _plan_state(plan_name: str) -> str:
    plan = plan_name.strip().lower()
    if not plan:
        return "unknown"
    if "trial" in plan:
        return "trial"
    if plan in {"free", "basic", "starter"}:
        return "free"
    if any(token in plan for token in ("pro", "team", "enterprise", "premium", "ultimate")):
        return "subscribed"
    return plan


def parse_user_message(fields: list[ProtoField]) -> dict[str, Any]:
    return {
        "synthetic_api_key": _first_text(fields, 1),
        "name": _first_text(fields, 2),
        "email": _first_text(fields, 3) or _first_text(fields, 9),
        "user_id": _first_text(fields, 6),
        "team_id": _first_text(fields, 7),
        "role_code": _first_int(fields, 8),
    }


def parse_team_message(fields: list[ProtoField]) -> dict[str, Any]:
    return {
        "team_id": _first_text(fields, 1),
        "team_name": _first_text(fields, 2),
        "plan_code": _first_int(fields, 14),
        "created_at": _parse_timestamp_message(fields, 9),
        "period_start": _parse_timestamp_message(fields, 20),
        "period_end": _parse_timestamp_message(fields, 21),
    }


def parse_plan_message(fields: list[ProtoField]) -> dict[str, Any]:
    plan_name = _first_text(fields, 2)
    return {
        "plan_code": _first_int(fields, 1),
        "plan_name": plan_name,
        "plan_state": _plan_state(plan_name),
        "enabled": bool(_first_int(fields, 3)),
        "is_trial": bool(_first_int(fields, 4)),
        "context_limit": _first_int(fields, 7),
        "daily_limit": _first_int(fields, 8),
        "seat_limit": _first_int(fields, 9),
        "monthly_limit": _first_int(fields, 10),
        "prompt_credits_limit": _first_int(fields, 12),
        "flow_action_credits_limit": _first_int(fields, 13),
    }


def parse_current_user_response(content: bytes) -> dict[str, Any]:
    fields = parse_proto(content)
    user = parse_user_message(_first_msg(fields, 1))
    team = parse_team_message(_first_msg(fields, 4))
    plan = parse_plan_message(_first_msg(fields, 6))
    return {
        "user": user,
        "team": team,
        "plan": plan,
        "role": _first_text(fields, 2),
    }


def parse_post_auth_response(content: bytes) -> dict[str, str]:
    fields = parse_proto(content)
    return {
        "session_token": _first_text(fields, 1),
        "auth_token": _first_text(fields, 3),
        "account_id": _first_text(fields, 4),
        "org_id": _first_text(fields, 5),
    }


def parse_plan_status_response(content: bytes) -> dict[str, Any]:
    fields = parse_proto(content)
    wrapper = _first_msg(fields, 1)
    plan = parse_plan_message(_first_msg(wrapper, 1))
    prompt_limit = _first_int(wrapper, 8) or plan.get("prompt_credits_limit", 0)
    flow_limit = _first_int(wrapper, 9) or plan.get("flow_action_credits_limit", 0)
    prompt_remaining_percent = _first_int(wrapper, 14)
    flow_remaining_percent = _first_int(wrapper, 15)
    return {
        "plan": plan,
        "period_start": _parse_timestamp_message(wrapper, 2),
        "period_end": _parse_timestamp_message(wrapper, 3),
        "prompt_credits_limit": prompt_limit,
        "flow_action_credits_limit": flow_limit,
        "prompt_remaining_percent": prompt_remaining_percent,
        "flow_action_remaining_percent": flow_remaining_percent,
        "cycle_start_at": _first_int(wrapper, 17),
        "cycle_end_at": _first_int(wrapper, 18),
    }


def parse_stripe_subscription_state(content: bytes) -> dict[str, Any]:
    fields = parse_proto(content)
    return {
        "email": _first_text(fields, 1),
        "period_start": _parse_timestamp_message(fields, 5),
        "period_end": _parse_timestamp_message(fields, 6),
        "plan_code": _first_int(fields, 8),
    }


def parse_subscribe_to_plan_response(content: bytes) -> dict[str, str]:
    fields = parse_proto(content)
    return {"checkout_url": _first_text(fields, 1)}


def build_account_overview(
    *,
    current_user: dict[str, Any],
    plan_status: dict[str, Any],
    stripe_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    user = dict(current_user.get("user") or {})
    team = dict(current_user.get("team") or {})
    plan = dict(plan_status.get("plan") or current_user.get("plan") or {})
    stripe_state = dict(stripe_state or {})
    plan_name = _as_text(plan.get("plan_name") or "unknown")
    plan_state = _as_text(plan.get("plan_state") or _plan_state(plan_name))
    prompt_limit = _as_int(plan_status.get("prompt_credits_limit") or plan.get("prompt_credits_limit"))
    flow_limit = _as_int(plan_status.get("flow_action_credits_limit") or plan.get("flow_action_credits_limit"))
    prompt_remaining = plan_status.get("prompt_remaining_percent")
    flow_remaining = plan_status.get("flow_action_remaining_percent")

    usage_breakdowns = []
    if prompt_limit or prompt_remaining not in (None, ""):
        usage_breakdowns.append({
            "display_name": "Prompt Credits",
            "usage_limit": prompt_limit or "",
            "remaining_usage": f"{prompt_remaining}%" if prompt_remaining not in (None, "") else "",
            "current_usage": f"{max(0, 100 - _as_int(prompt_remaining))}%" if prompt_remaining not in (None, "") else "",
        })
    if flow_limit or flow_remaining not in (None, ""):
        usage_breakdowns.append({
            "display_name": "Flow Action Credits",
            "usage_limit": flow_limit or "",
            "remaining_usage": f"{flow_remaining}%" if flow_remaining not in (None, "") else "",
            "current_usage": f"{max(0, 100 - _as_int(flow_remaining))}%" if flow_remaining not in (None, "") else "",
        })

    chips = [chip for chip in [
        "有效" if user else "",
        plan_name if plan_name and plan_name != "unknown" else "",
        f"Prompt {prompt_remaining}%" if prompt_remaining not in (None, "") else "",
        f"Flow {flow_remaining}%" if flow_remaining not in (None, "") else "",
    ] if chip]

    return {
        "platform": "windsurf",
        "checked_at": _utcnow_iso(),
        "valid": bool(user),
        "remote_email": _as_text(user.get("email") or stripe_state.get("email")),
        "remote_user": user,
        "team": team,
        "team_id": _as_text(team.get("team_id") or user.get("team_id")),
        "team_name": _as_text(team.get("team_name")),
        "plan": plan_name,
        "plan_name": plan_name,
        "plan_state": plan_state,
        "membership_type": plan_name,
        "prompt_credits_limit": prompt_limit,
        "flow_action_credits_limit": flow_limit,
        "prompt_remaining_percent": prompt_remaining,
        "flow_action_remaining_percent": flow_remaining,
        "remaining_credits": " / ".join([
            part for part in [
                f"Prompt {prompt_remaining}%" if prompt_remaining not in (None, "") else "",
                f"Flow {flow_remaining}%" if flow_remaining not in (None, "") else "",
            ] if part
        ]),
        "plan_credits": " / ".join([
            part for part in [
                f"Prompt {prompt_limit}" if prompt_limit else "",
                f"Flow {flow_limit}" if flow_limit else "",
            ] if part
        ]),
        "next_reset_at": _as_int(plan_status.get("cycle_end_at") or plan_status.get("period_end") or stripe_state.get("period_end")),
        "usage_breakdowns": usage_breakdowns,
        "chips": chips,
    }


def summarize_account_state(state: dict[str, Any], *, fallback_email: str = "") -> dict[str, Any]:
    overview = build_account_overview(
        current_user=dict(state.get("current_user") or {}),
        plan_status=dict(state.get("plan_status") or {}),
        stripe_state=dict(state.get("stripe_subscription") or {}),
    )
    if not overview.get("remote_email") and fallback_email:
        overview["remote_email"] = fallback_email
    plan_name = _as_text(overview.get("plan_name") or "unknown")
    message_parts = [f"当前套餐: {plan_name}"]
    if overview.get("remaining_credits"):
        message_parts.append(f"剩余额度: {overview['remaining_credits']}")
    return {
        "valid": bool(overview.get("valid")),
        "message": "，".join(message_parts),
        "remote_user": overview.get("remote_user", {}),
        "team": overview.get("team", {}),
        "membership_type": plan_name,
        "plan": plan_name,
        "plan_name": plan_name,
        "plan_state": overview.get("plan_state", "unknown"),
        "remaining_credits": overview.get("remaining_credits", ""),
        "plan_credits": overview.get("plan_credits", ""),
        "next_reset_at": overview.get("next_reset_at", 0),
        "usage_breakdowns": overview.get("usage_breakdowns", []),
        "prompt_credits_limit": overview.get("prompt_credits_limit", 0),
        "flow_action_credits_limit": overview.get("flow_action_credits_limit", 0),
        "prompt_remaining_percent": overview.get("prompt_remaining_percent"),
        "flow_action_remaining_percent": overview.get("flow_action_remaining_percent"),
        "account_overview": overview,
    }


def extract_windsurf_account_context(account: Any) -> dict[str, str]:
    extra = dict(getattr(account, "extra", {}) or {})
    overview = dict(extra.get("account_overview") or {})
    legacy_extra = dict(overview.get("legacy_extra") or {})
    return {
        "session_token": _as_text(
            extra.get("session_token")
            or extra.get("sessionToken")
            or extra.get("legacy_token")
            or legacy_extra.get("session_token")
            or getattr(account, "token", "")
        ),
        "auth_token": _as_text(extra.get("auth_token") or extra.get("authToken") or legacy_extra.get("auth_token")),
        "account_id": _as_text(extra.get("account_id") or extra.get("accountId") or legacy_extra.get("account_id")),
        "org_id": _as_text(extra.get("org_id") or extra.get("orgId") or legacy_extra.get("org_id")),
    }


class WindsurfClient:
    def __init__(self, *, proxy: str | None = None, log_fn: Callable[[str], None] = print):
        # ★ 修复: 根据是否使用 curl_cffi 初始化 Session
        if USE_CURL_CFFI:
            try:
                self.s = curl_requests.Session()
                self.s.impersonate = "chrome131"
            except Exception as e:
                print(f"[警告] curl_cffi Session 创建失败 ({e})，回退到标准 requests")
                self.s = requests.Session()
                # ★ 增加连接池大小，支持高并发（仅标准requests）
                from requests.adapters import HTTPAdapter
                adapter = HTTPAdapter(pool_connections=100, pool_maxsize=100)
                self.s.mount("http://", adapter)
                self.s.mount("https://", adapter)
        else:
            self.s = requests.Session()
            # ★ 增加连接池大小，支持高并发
            from requests.adapters import HTTPAdapter
            adapter = HTTPAdapter(pool_connections=100, pool_maxsize=100)
            self.s.mount("http://", adapter)
            self.s.mount("https://", adapter)
        
        if proxy:
            self.s.proxies = {"http": proxy, "https": proxy}
        self.s.headers.update({
            "user-agent": UA,
            "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
            "sec-ch-ua": '"Google Chrome";v="147", "Not.A/Brand";v="8", "Chromium";v="147"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "dnt": "1",
        })
        self.log = log_fn

    def _build_requests_fallback_session(self) -> requests.Session:
        fallback_session = requests.Session()
        if getattr(self.s, "proxies", None):
            fallback_session.proxies.update(dict(self.s.proxies))
        fallback_session.headers.update(dict(self.s.headers))
        for cookie in self.s.cookies:
            try:
                fallback_session.cookies.set(cookie.name, cookie.value, domain=cookie.domain, path=cookie.path)
            except Exception:
                fallback_session.cookies.set(cookie.name, cookie.value)
        return fallback_session

    def _should_retry_with_requests(self, exc: Exception) -> bool:
        text = str(exc or "")
        lowered = text.lower()
        markers = (
            "curl: (77)",
            "curl: (35)",
            "tls connect error",
            "openssl_internal",
            "invalid library",
            "error setting certificate verify locations",
        )
        if any(marker in lowered for marker in markers):
            return True
        module_name = str(getattr(exc.__class__, "__module__", "") or "").lower()
        return "curl_cffi" in module_name

    def _json_post(self, path: str, payload: dict[str, Any], *, referer: str = "/account/register") -> dict[str, Any]:
        # ★ 错峰延迟，避免同时轰炸服务器（独立延迟，不限制总并发）
        _staggered_delay(0.05, 0.2)
        
        url = f"{WINDSURF_BASE}{path}"
        headers = {
            "accept": "*/*",
            "content-type": "application/json",
            "origin": WINDSURF_BASE,
            "referer": f"{WINDSURF_BASE}{referer}",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        try:
            response = self.s.post(
                url,
                json=payload,
                headers=headers,
                timeout=30,
            )
        except Exception as exc:
            if not self._should_retry_with_requests(exc):
                raise
            self.log(f"[WindsurfDiag][core][requests-fallback] json path={path} reason={exc}")
            response = self._build_requests_fallback_session().post(
                url,
                json=payload,
                headers=headers,
                timeout=30,
            )
        if response.status_code >= 400:
            raise RuntimeError(f"{path} 失败: HTTP {response.status_code} {response.text[:200]}")
        data = response.json()
        if isinstance(data, dict):
            return data
        raise RuntimeError(f"{path} 返回格式异常")

    def _proto_post(
        self,
        method: str,
        body: bytes,
        *,
        account_id: str = "",
        org_id: str = "",
        session_token: str = "",
        auth1_token: str = "",
        referer: str = "/profile",
    ) -> bytes:
        # ★ 错峰延迟，避免同时轰炸服务器（独立延迟，不限制总并发）
        _staggered_delay(0.05, 0.2)
        
        headers = {
            "accept": "*/*",
            "content-type": "application/proto",
            "connect-protocol-version": "1",
            "origin": WINDSURF_BASE,
            "referer": f"{WINDSURF_BASE}{referer}",
            "sec-fetch-site": "same-origin",
            "sec-fetch-mode": "cors",
            "sec-fetch-dest": "empty",
        }
        if account_id:
            headers["X-Devin-Account-Id"] = account_id
        if org_id:
            headers["X-Devin-Primary-Org-Id"] = org_id
        if session_token:
            headers["X-Devin-Session-Token"] = session_token
            headers["X-Auth-Token"] = session_token
        if auth1_token:
            headers["X-Devin-Auth1-Token"] = auth1_token
        url = f"{WINDSURF_BASE}{SEAT_SERVICE}/{method}"
        self.log(
            "[WindsurfDiag][core][request] "
            + _diag_auth_snapshot(
                method=method,
                account_id=account_id,
                org_id=org_id,
                session_token=session_token,
                auth1_token=auth1_token,
            )
            + " headers="
            + str({
                "has_X-Devin-Account-Id": "X-Devin-Account-Id" in headers,
                "has_X-Devin-Primary-Org-Id": "X-Devin-Primary-Org-Id" in headers,
                "has_X-Devin-Session-Token": "X-Devin-Session-Token" in headers,
                "has_X-Auth-Token": "X-Auth-Token" in headers,
                "has_X-Devin-Auth1-Token": "X-Devin-Auth1-Token" in headers,
                "referer": headers.get("referer", ""),
            })
        )
        try:
            response = self.s.post(
                url,
                data=body,
                headers=headers,
                timeout=30,
            )
        except Exception as exc:
            if not self._should_retry_with_requests(exc):
                raise
            self.log(f"[WindsurfDiag][core][requests-fallback] proto method={method} reason={exc}")
            response = self._build_requests_fallback_session().post(
                url,
                data=body,
                headers=headers,
                timeout=30,
            )
        if (
            response.status_code == 401
            and auth1_token
            and "missing required header: X-Devin-Auth1-Token" in str(response.text or "")
        ):
            self.log("Windsurf proto request missing auth1 header on curl_cffi path, retrying with requests...")
            fallback_response = self._build_requests_fallback_session().post(
                url,
                data=body,
                headers=headers,
                timeout=30,
            )
            fallback_content = bytes(fallback_response.content or b"")
            fallback_text = str(getattr(fallback_response, "text", "") or "")
            fallback_body = (
                _format_proto_response_summary(method, fallback_content)
                if fallback_response.status_code < 400
                else fallback_text[:200]
            )
            self.log(
                f"[WindsurfDiag][core][fallback-response] method={method} "
                f"status={fallback_response.status_code} body={fallback_body}"
            )
            if fallback_response.status_code < 400:
                return fallback_content
            response = fallback_response
        response_content = bytes(response.content or b"")
        response_text = str(getattr(response, "text", "") or "")
        response_body = (
            _format_proto_response_summary(method, response_content)
            if response.status_code < 400
            else response_text[:200]
        )
        self.log(
            f"[WindsurfDiag][core][response] method={method} status={response.status_code} body={response_body}"
        )
        if response.status_code >= 400:
            if method == "SubscribeToPlan" and "failed_precondition" in response_text and "not eligible for a pro trial" in response_text:
                self.log("[WindsurfDiag][core][trial-ineligible] 服务端拒绝 Pro Trial：当前账号资格不满足，注册/鉴权链路本身已成功")
            raise RuntimeError(f"{method} 失败: HTTP {response.status_code} {_normalize_proto_error(method, response_text)}")
        return response_content

    def check_user_login_method(self, email: str) -> None:
        self._proto_post("CheckUserLoginMethod", _field_string(1, email), referer="/account/register")

    def fetch_connections(self, email: str) -> dict[str, Any]:
        return self._json_post("/_devin-auth/connections", {"product": "windsurf", "email": email})

    def start_email_signup(self, email: str) -> str:
        self.log(f"Step1: 发送 Windsurf 验证码到 {email}")
        data = self._json_post(
            "/_devin-auth/email/start",
            {"email": email, "mode": "signup", "product": "Windsurf"},
        )
        token = _as_text(data.get("email_verification_token"))
        if not token:
            raise RuntimeError("Windsurf 未返回 email_verification_token")
        return token

    def complete_email_signup(self, *, email: str, verification_token: str, code: str, password: str, name: str) -> dict[str, Any]:
        self.log("Step2: 提交 Windsurf 邮箱验证码")
        data = self._json_post(
            "/_devin-auth/email/complete",
            {
                "email_verification_token": verification_token,
                "code": code,
                "mode": "signup",
                "password": password,
                "name": name,
            },
        )
        auth_token = _as_text(data.get("token"))
        if not auth_token:
            raise RuntimeError("Windsurf 未返回 auth token")
        return data

    def login_with_password(self, email: str, password: str) -> dict[str, str]:
        """用邮箱+密码登录已有账号，返回 session_token 等信息"""
        self.log(f"密码登录 Windsurf: {email}")
        start_data = self._json_post(
            "/_devin-auth/email/start",
            {"email": email, "mode": "login", "product": "Windsurf"},
        )
        verification_token = _as_text(start_data.get("email_verification_token"))
        if not verification_token:
            raise RuntimeError("Windsurf 登录未返回 email_verification_token")
        data = self._json_post(
            "/_devin-auth/email/complete",
            {
                "email_verification_token": verification_token,
                "mode": "login",
                "password": password,
            },
        )
        auth_token = _as_text(data.get("token"))
        if not auth_token:
            raise RuntimeError("Windsurf 密码登录未返回 auth token")
        return self.post_auth(auth_token)

    def post_auth(self, auth_token: str) -> dict[str, str]:
        self.log("Step3: 兑换 Windsurf session")
        content = self._proto_post(
            "WindsurfPostAuth",
            _field_string(1, auth_token),
            auth1_token=auth_token,
            referer="/account/register",
        )
        data = parse_post_auth_response(content)
        if not data.get("auth_token"):
            data["auth_token"] = auth_token
        self.log(
            "[WindsurfDiag][core][post_auth] "
            + _diag_auth_snapshot(
                method="WindsurfPostAuth(parsed)",
                account_id=data.get("account_id", ""),
                org_id=data.get("org_id", ""),
                session_token=data.get("session_token", ""),
                auth1_token=data.get("auth_token", ""),
            )
        )
        if not data.get("session_token"):
            raise RuntimeError("Windsurf 未返回 session_token")
        return data

    def _auth_body(self, session_token: str, *, include_plan_status_flag: bool = False) -> bytes:
        body = _field_string(1, session_token)
        if include_plan_status_flag:
            body += _field_varint(2, 1)
        return body

    def get_current_user(self, session_token: str, *, account_id: str = "", org_id: str = "") -> dict[str, Any]:
        content = self._proto_post(
            "GetCurrentUser",
            self._auth_body(session_token),
            account_id=account_id,
            org_id=org_id,
            session_token=session_token,
        )
        return parse_current_user_response(content)

    def get_plan_status(self, session_token: str, *, account_id: str = "", org_id: str = "") -> dict[str, Any]:
        content = self._proto_post(
            "GetPlanStatus",
            self._auth_body(session_token, include_plan_status_flag=True),
            account_id=account_id,
            org_id=org_id,
            session_token=session_token,
            referer="/subscription/usage",
        )
        return parse_plan_status_response(content)

    def get_stripe_subscription_state(self, session_token: str, *, account_id: str = "", org_id: str = "") -> dict[str, Any]:
        content = self._proto_post(
            "GetStripeSubscriptionState",
            self._auth_body(session_token),
            account_id=account_id,
            org_id=org_id,
            session_token=session_token,
            referer="/subscription/manage-plan",
        )
        return parse_stripe_subscription_state(content)

    def check_pro_trial_eligibility(self, session_token: str, *, account_id: str = "", org_id: str = "") -> bool:
        content = self._proto_post(
            "CheckProTrialEligibility",
            self._auth_body(session_token),
            account_id=account_id,
            org_id=org_id,
            session_token=session_token,
            referer="/pricing",
        )
        fields = parse_proto(content)
        return bool(_first_int(fields, 1))

    def subscribe_to_plan(
        self,
        session_token: str,
        *,
        account_id: str = "",
        org_id: str = "",
        auth1_token: str = "",
        turnstile_token: str,
        success_url: str = "",
        cancel_url: str = "",
    ) -> dict[str, str]:
        token = _as_text(turnstile_token)
        if not token:
            raise RuntimeError("缺少 Turnstile token，无法调用 Windsurf SubscribeToPlan")
        success = success_url or f"{WINDSURF_BASE}/subscription/pending?expect_tier=trial"
        cancel = cancel_url or f"{WINDSURF_BASE}/plan?plan_cancelled=true&plan_tier=trial"
        billing_referer = f"/billing/individual?plan=9&turnstile_token={quote(token, safe='')}"
        body = b"".join([
            _field_string(1, session_token),
            _field_varint(3, 1),
            _field_string(4, success),
            _field_string(5, cancel),
            _field_varint(8, 2),
            _field_varint(9, 1),
            _field_string(10, token),
        ])
        content = self._proto_post(
            "SubscribeToPlan",
            body,
            account_id=account_id,
            org_id=org_id,
            session_token=session_token,
            auth1_token=auth1_token,
            referer=billing_referer,
        )
        result = parse_subscribe_to_plan_response(content)
        if not result.get("checkout_url"):
            raise RuntimeError("Windsurf SubscribeToPlan 未返回 checkout_url")
        return result

    def load_account_state(self, *, session_token: str, account_id: str = "", org_id: str = "", fallback_email: str = "") -> dict[str, Any]:
        if not session_token:
            raise RuntimeError("账号缺少 Windsurf session_token")
        current_user = self.get_current_user(session_token, account_id=account_id, org_id=org_id)
        plan_status = self.get_plan_status(session_token, account_id=account_id, org_id=org_id)
        stripe_state: dict[str, Any] = {}
        try:
            stripe_state = self.get_stripe_subscription_state(session_token, account_id=account_id, org_id=org_id)
        except Exception as exc:
            stripe_state = {"error": str(exc)}
        state = {
            "current_user": current_user,
            "plan_status": plan_status,
            "stripe_subscription": stripe_state,
        }
        state["summary"] = summarize_account_state(state, fallback_email=fallback_email)
        return state


def load_windsurf_account_state(
    account: Any,
    *,
    proxy: str | None = None,
    log_fn: Callable[[str], None] = print,
) -> dict[str, Any]:
    context = extract_windsurf_account_context(account)
    client = WindsurfClient(proxy=proxy, log_fn=log_fn)
    return client.load_account_state(
        session_token=context["session_token"],
        account_id=context["account_id"],
        org_id=context["org_id"],
        fallback_email=getattr(account, "email", ""),
    )
