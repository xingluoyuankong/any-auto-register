"""Windsurf 平台插件。"""
from __future__ import annotations

import random

from core.base_mailbox import BaseMailbox
from core.base_platform import Account, AccountStatus, BasePlatform, RegisterConfig
from core.registration import BrowserRegistrationAdapter, OtpSpec, ProtocolMailboxAdapter, RegistrationResult
from core.registration.helpers import resolve_timeout
from core.registry import register
from platforms.windsurf.core import load_windsurf_account_state


def _status_from_overview(overview: dict) -> AccountStatus:
    plan_state = str((overview or {}).get("plan_state") or "").strip().lower()
    if plan_state == "subscribed":
        return AccountStatus.SUBSCRIBED
    if plan_state == "trial":
        return AccountStatus.TRIAL
    if plan_state == "free":
        return AccountStatus.REGISTERED
    if plan_state == "expired":
        return AccountStatus.EXPIRED
    return AccountStatus.REGISTERED


def _default_name(email: str) -> str:
    local = (email or "").split("@", 1)[0].strip()
    cleaned = "".join(ch if ch.isalpha() else " " for ch in local).strip()
    if cleaned:
        return " ".join(part.capitalize() for part in cleaned.split()[:2])
    return "Windsurf User"


@register
class WindsurfPlatform(BasePlatform):
    name = "windsurf"
    display_name = "Windsurf"
    version = "1.0.0"
    supported_executors = ["protocol", "headless", "headed"]
    supported_identity_modes = ["mailbox"]
    protocol_captcha_order = ("2captcha", "capsolver", "auto")
    capabilities = [
        "query_state",              # 查询账号状态/额度
        "check_trial",              # 检查 Pro Trial 资格
        "generate_link",            # 生成 Pro Trial Stripe 链接（自动打码）
        "generate_link_browser",    # 生成 Pro Trial Stripe 链接（浏览器）
        "switch_desktop",           # 切换到桌面应用
    ]
    capability_overrides = {
        "generate_link": {
            "label": "生成 Pro Trial 链接（自动打码）",
            "params": [
                {"key": "turnstile_token", "label": "Turnstile Token（可空，自动打码）", "type": "text"},
            ],
        },
        "generate_link_browser": {
            "label": "生成 Pro Trial 链接（浏览器）",
            "params": [
                {"key": "turnstile_token", "label": "Turnstile Token（可空，自动打码）", "type": "text"},
                {"key": "timeout", "label": "等待秒数（默认 180）", "type": "number"},
                {"key": "headless", "label": "无头模式", "type": "text", "options": ["false", "true"]},
            ],
            "sync": False,
        },
        "switch_desktop": {
            "label": "切换桌面应用（纯协议）",
        },
    }

    def __init__(self, config: RegisterConfig = None, mailbox: BaseMailbox = None):
        super().__init__(config)
        self.mailbox = mailbox

    def _map_windsurf_result(self, result: dict) -> RegistrationResult:
        overview = dict(result.get("account_overview") or {})
        return RegistrationResult(
            email=result["email"],
            password=result.get("password", ""),
            user_id=result.get("user_id", ""),
            token=result.get("session_token", ""),
            status=_status_from_overview(overview),
            extra={
                "name": result.get("name", ""),
                "auth_token": result.get("auth_token", ""),
                "session_token": result.get("session_token", ""),
                "account_id": result.get("account_id", ""),
                "org_id": result.get("org_id", ""),
                "account_overview": overview,
                "state_summary": result.get("state_summary", {}),
            },
        )

    def build_protocol_mailbox_adapter(self):
        def _build_worker(ctx, artifacts):
            from platforms.windsurf.protocol_mailbox import WindsurfProtocolMailboxWorker

            return WindsurfProtocolMailboxWorker(proxy=ctx.proxy, log_fn=ctx.log)

        def _run_worker(worker, ctx, artifacts):
            return worker.run(
                email=ctx.identity.email,
                password=ctx.password or "",
                name=str(ctx.extra.get("name") or _default_name(ctx.identity.email)),
                otp_callback=artifacts.otp_callback,
            )

        return ProtocolMailboxAdapter(
            result_mapper=lambda ctx, result: self._map_windsurf_result(result),
            worker_builder=_build_worker,
            register_runner=_run_worker,
            otp_spec=OtpSpec(
                keyword="Windsurf",
                code_pattern=r"\b(\d{6})\b",
                wait_message="等待 Windsurf 邮箱验证码...",
                success_label="验证码",
                timeout=resolve_timeout(self.config.extra or {}, ("windsurf_otp_timeout", "otp_timeout"), 300),
            ),
        )

    def build_browser_registration_adapter(self):
        def _build_worker(ctx, artifacts):
            from platforms.windsurf.browser_register import WindsurfBrowserRegister

            return WindsurfBrowserRegister(
                headless=(ctx.executor_type == "headless"),
                proxy=ctx.proxy,
                otp_callback=artifacts.otp_callback,
                log_fn=ctx.log,
            )

        def _run_worker(worker, ctx, artifacts):
            return worker.run(
                email=ctx.identity.email,
                password=ctx.password or "",
                name=str(ctx.extra.get("name") or _default_name(ctx.identity.email)),
            )

        return BrowserRegistrationAdapter(
            result_mapper=lambda ctx, result: self._map_windsurf_result(result),
            browser_worker_builder=_build_worker,
            browser_register_runner=_run_worker,
            otp_spec=OtpSpec(
                keyword="Windsurf",
                code_pattern=r"\b(\d{6})\b",
                wait_message="等待 Windsurf 邮箱验证码...",
                success_label="验证码",
                timeout=resolve_timeout(self.config.extra or {}, ("windsurf_otp_timeout", "otp_timeout"), 300),
            ),
        )

    def _load_state(self, account: Account) -> dict:
        return load_windsurf_account_state(
            account,
            proxy=self.config.proxy if self.config else None,
            log_fn=self.log,
        )

    def check_valid(self, account: Account) -> bool:
        try:
            state = self._load_state(account)
        except Exception:
            self._last_check_overview = {}
            return False
        summary = dict(state.get("summary") or {})
        overview = dict(summary.get("account_overview") or {})
        self._last_check_overview = overview
        return bool(summary.get("valid"))

    def get_last_check_overview(self) -> dict:
        return dict(getattr(self, "_last_check_overview", {}) or {})

    def get_desktop_state(self) -> dict:
        from platforms.windsurf.switch import get_windsurf_desktop_state

        return get_windsurf_desktop_state()

    def _handle_switch_desktop(self, account: Account, params: dict) -> dict:
        """
        Handle switch_desktop capability for Windsurf.

        纯协议实现：
        1. 用 session_token 调 GetOneTimeAuthToken → 获取 OTT
        2. 通过 windsurf:// deep link 传给 Windsurf → 完成认证切换
        """
        from platforms.windsurf.core import extract_windsurf_account_context
        from platforms.windsurf.switch import (
            get_windsurf_desktop_state,
            switch_windsurf_account,
        )

        context = extract_windsurf_account_context(account)
        session_token = context["session_token"]
        if not session_token:
            return {"ok": False, "error": "账号缺少 session_token"}

        self.log(f"正在切换到: {account.email}")
        proxy = self.config.proxy if self.config else None
        ok, msg = switch_windsurf_account(
            session_token=session_token,
            proxy=proxy,
            account_id=context["account_id"],
            org_id=context["org_id"],
        )

        if not ok:
            return {"ok": False, "error": msg}

        return {
            "ok": True,
            "data": {
                "message": msg,
                "email": account.email,
                "desktop_app_state": get_windsurf_desktop_state(),
            },
        }

    def _handle_generate_link_browser(self, account: Account, params: dict) -> dict:
        """Handle generate_link_browser capability for Windsurf."""
        if not str(account.password or "").strip():
            return {"ok": False, "error": "账号缺少 Windsurf 密码，无法执行浏览器自动化"}

        turnstile_token = str(params.get("turnstile_token") or "").strip()
        if turnstile_token:
            self.log("使用提供的 Turnstile token 作为浏览器流程回退")
        else:
            self.log("未提供 Turnstile token，将在页面上自动过验证")
        headless_param = params.get("headless")
        if headless_param in (None, ""):
            headless = self.config.executor_type == "headless"
        else:
            headless = str(headless_param).strip().lower() not in {"0", "false", "no", "off", "not"}

        from platforms.windsurf.browser_register import generate_checkout_link_via_windsurf_ui

        result = generate_checkout_link_via_windsurf_ui(
            email=str(account.email or ""),
            password=str(account.password or ""),
            turnstile_token=turnstile_token,
            timeout=int(params.get("timeout") or 180),
            proxy=self.config.proxy if self.config else None,
            headless=headless,
            log_fn=self.log,
        )
        return {
            "ok": True,
            "data": {
                **result,
                "message": "Windsurf Pro Trial Stripe 链接已生成",
            },
        }

    def _handle_query_state(self, account: Account, params: dict) -> dict:
        """Handle query_state capability for Windsurf."""
        state = self._load_state(account)
        summary = dict(state.get("summary") or {})
        overview = dict(summary.get("account_overview") or {})
        return {
            "ok": True,
            "data": {
                **summary,
                "account_overview": overview,
                "quota_note": "Windsurf quota from website application/proto interface; currently parsing Prompt Credits and Flow Action Credits limits and remaining percentages.",
            },
        }

    def _handle_check_trial(self, account: Account, params: dict) -> dict:
        """Handle check_trial capability for Windsurf."""
        from platforms.windsurf.core import WindsurfClient, extract_windsurf_account_context

        context = extract_windsurf_account_context(account)
        if not context["session_token"]:
            return {"ok": False, "error": "Account missing Windsurf session_token"}
        client = WindsurfClient(proxy=self.config.proxy if self.config else None, log_fn=self.log)
        eligible = client.check_pro_trial_eligibility(
            context["session_token"],
            account_id=context["account_id"],
            org_id=context["org_id"],
        )
        return {"ok": True, "data": {"trial_eligible": eligible, "message": "Eligible" if eligible else "Not eligible"}}

    def _handle_generate_link(self, account: Account, params: dict) -> dict:
        """Handle generate_link capability for Windsurf."""
        from platforms.windsurf.core import WINDSURF_TURNSTILE_SITEKEY, WINDSURF_BASE, WindsurfClient, extract_windsurf_account_context

        context = extract_windsurf_account_context(account)
        if not context["session_token"]:
            return {"ok": False, "error": "Account missing Windsurf session_token"}

        turnstile_token = str(params.get("turnstile_token") or "").strip()
        if not turnstile_token:
            try:
                self.log("Auto-getting Windsurf Turnstile token...")
                turnstile_token = self.solve_turnstile_with_fallback(
                    f"{WINDSURF_BASE}/pricing",
                    WINDSURF_TURNSTILE_SITEKEY,
                )
            except Exception as exc:
                return {
                    "ok": False,
                    "error": (
                        "Generating Windsurf Pro Trial link requires Turnstile token."
                        f"Auto-solve failed: {exc}."
                        "You can manually fill turnstile_token in action parameters, or use browser-assisted generation."
                    ),
                }

        client = WindsurfClient(proxy=self.config.proxy if self.config else None, log_fn=self.log)

        # 先做 Pro Trial 资格检查，但无论结果如何都继续尝试 SubscribeToPlan。
        # 原因：服务端资格检查与最终订阅链路并不完全等价；历史上即使 trial_eligible=False，
        # 继续打订阅接口仍有机会生成 checkout / 升级链接。
        trial_eligible = False
        try:
            trial_eligible = client.check_pro_trial_eligibility(
                context["session_token"],
                account_id=context["account_id"],
                org_id=context["org_id"],
            )
            self.log(f"Windsurf Pro Trial 资格检查结果: {'符合' if trial_eligible else '不符合'}")
            if not trial_eligible:
                self.log("Windsurf trial_eligible=False，继续尝试 SubscribeToPlan 恢复历史生成链接能力")
        except Exception as exc:
            self.log(f"Windsurf Pro Trial 资格检查失败，将继续尝试生成链接: {exc}")

        def _subscribe_with_optional_auth(session_token: str, **kwargs):
            try:
                return client.subscribe_to_plan(session_token, **kwargs)
            except TypeError as exc:
                if "auth1_token" not in str(exc) or "unexpected keyword argument" not in str(exc):
                    raise
                retry_kwargs = dict(kwargs)
                retry_kwargs.pop("auth1_token", None)
                return client.subscribe_to_plan(session_token, **retry_kwargs)

        def _is_captcha_error(exc: Exception) -> bool:
            """判断是否为验证码验证失败错误"""
            exc_str = str(exc).lower()
            return any(keyword in exc_str for keyword in [
                "captcha validation failed",
                "failed_precondition",
                "turnstile",
                "captcha",
            ])

        refreshed_auth: dict[str, str] = {}
        subscribe_kwargs = {
            "account_id": context["account_id"],
            "org_id": context["org_id"],
            "turnstile_token": turnstile_token,
        }
        if context.get("auth_token"):
            subscribe_kwargs["auth1_token"] = context.get("auth_token", "")

        # 记录将要使用的参数（隐藏敏感信息）
        self.log(f"调用 SubscribeToPlan: account_id={context.get('account_id', '')[:8]}..., "
                 f"turnstile_token={'已提供' if turnstile_token else '未提供'}")

        try:
            checkout = _subscribe_with_optional_auth(
                context["session_token"],
                **subscribe_kwargs,
            )
        except RuntimeError as exc:
            # 如果是验证码错误，直接返回友好的错误信息
            if _is_captcha_error(exc):
                self.log(f"Windsurf SubscribeToPlan 验证码验证失败: {exc}")
                return {
                    "ok": False,
                    "error": f"验证码验证失败: {str(exc)[:200]}",
                    "data": {
                        "trial_eligible": trial_eligible,
                        "captcha_failed": True,
                        "message": "Turnstile 验证码验证失败，建议：1) 稍后重试 2) 更换 IP 地址 3) 使用浏览器模式",
                    },
                }
            if "HTTP 401" not in str(exc):
                raise
            self.log("Windsurf SubscribeToPlan returned 401, attempting session refresh...")
            # 1) Try auth_token refresh first
            if context.get("auth_token"):
                try:
                    refreshed_auth = client.post_auth(context["auth_token"])
                except Exception as re_exc:
                    self.log(f"auth_token refresh failed: {re_exc}")
            # 2) If auth_token also fails, re-login with password
            if not refreshed_auth.get("session_token") and str(getattr(account, 'password', '') or '').strip():
                self.log("auth_token refresh failed, attempting password re-login...")
                try:
                    refreshed_auth = client.login_with_password(
                        str(account.email or ""),
                        str(account.password),
                    )
                except Exception as login_exc:
                    self.log(f"Password login also failed: {login_exc}")
            if not refreshed_auth.get("session_token"):
                raise RuntimeError(f"Windsurf session refresh failed, original error: {exc}") from exc
            retry_subscribe_kwargs = {
                "account_id": refreshed_auth.get("account_id", "") or context["account_id"],
                "org_id": refreshed_auth.get("org_id", "") or context["org_id"],
                "turnstile_token": turnstile_token,
            }
            retry_auth1_token = refreshed_auth.get("auth_token", "") or context.get("auth_token", "")
            if retry_auth1_token:
                retry_subscribe_kwargs["auth1_token"] = retry_auth1_token
            try:
                checkout = _subscribe_with_optional_auth(
                    refreshed_auth["session_token"],
                    **retry_subscribe_kwargs,
                )
            except RuntimeError as retry_exc:
                # 重试时仍然可能遇到验证码错误
                if _is_captcha_error(retry_exc):
                    self.log(f"Windsurf SubscribeToPlan (重试后) 验证码验证失败: {retry_exc}")
                    return {
                        "ok": False,
                        "error": f"验证码验证失败（重试后）: {str(retry_exc)[:200]}",
                        "data": {
                            "trial_eligible": trial_eligible,
                            "captcha_failed": True,
                            "session_refreshed": True,
                            "message": "Turnstile 验证码验证失败（Session 刷新后），建议：1) 稍后重试 2) 更换 IP 地址 3) 使用浏览器模式",
                        },
                    }
                raise
        checkout_url = str(checkout.get("checkout_url") or "").strip()
        payment_channel = "checkout"
        cashier_url = checkout_url
        extra_payload: dict = {}
        refreshed_credentials = {
            key: value
            for key, value in {
                "session_token": refreshed_auth.get("session_token", "") or context.get("session_token", ""),
                "account_id": refreshed_auth.get("account_id", "") or context.get("account_id", ""),
                "org_id": refreshed_auth.get("org_id", "") or context.get("org_id", ""),
                "auth_token": refreshed_auth.get("auth_token", "") or context.get("auth_token", ""),
            }.items()
            if value
        }
        return {
            "ok": True,
            "data": {
                "url": cashier_url,
                "cashier_url": cashier_url,
                "checkout_url": checkout_url,
                "payment_channel": payment_channel,
                "trial_eligible": trial_eligible,
                "session_refreshed": bool(refreshed_auth),
                **refreshed_credentials,
                **extra_payload,
                "message": "Windsurf Pro Trial Stripe link generated",
            },
        }

    
    def get_quota(self, account: Account) -> dict:
        state = self._load_state(account)
        return dict((state.get("summary") or {}).get("account_overview") or {})
