"""Kiro 平台插件 - 基于 AWS Builder ID 注册"""
from core.base_platform import BasePlatform, Account, AccountStatus, RegisterConfig
from core.base_mailbox import BaseMailbox
from core.registration import BrowserRegistrationAdapter, OtpSpec, ProtocolMailboxAdapter, ProtocolOAuthAdapter, RegistrationCapability, RegistrationResult
from core.registration.helpers import resolve_timeout
from core.registry import register


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 12:
        return value
    return f"{value[:6]}...{value[-4:]}"


def _kiro_local_matches_target(current: dict, access_token: str, refresh_token: str) -> bool:
    current_refresh = current.get("refreshToken", "")
    if current_refresh and refresh_token:
        return current_refresh == refresh_token
    current_access = current.get("accessToken", "")
    if current_access and access_token:
        return current_access == access_token
    return False


@register
class KiroPlatform(BasePlatform):
    name = "kiro"
    display_name = "Kiro"
    version = "1.0.0"
    supported_executors = ["headed", "headless", "protocol"]  # 支持协议模式
    supported_identity_modes = ["mailbox"]
    protocol_captcha_order = ("2captcha", "capsolver", "auto")

    # Declarative capabilities
    capabilities = [
        "switch_desktop",   # Switch to desktop app
        "refresh_token",    # Refresh token
        "query_state",      # Query account state/quota
    ]

    def __init__(self, config: RegisterConfig = None, mailbox: BaseMailbox = None):
        super().__init__(config)
        self.mailbox = mailbox

    def _prepare_registration_password(self, password: str | None) -> str | None:
        return password or ""

    def _map_kiro_result(self, result: dict, *, password: str = "", oauth_provider: str = "") -> RegistrationResult:
        return RegistrationResult(
            email=result["email"],
            password=password or result.get("password", ""),
            token=result.get("accessToken", ""),
            status=AccountStatus.REGISTERED,
            extra={
                "name": result.get("name", ""),
                "accessToken": result.get("accessToken", ""),
                "sessionToken": result.get("sessionToken", ""),
                "csrfToken": result.get("csrfToken", ""),
                "oauthProvider": oauth_provider or result.get("oauthProvider", ""),
                "clientId": result.get("clientId", ""),
                "clientSecret": result.get("clientSecret", ""),
                "refreshToken": result.get("refreshToken", ""),
            },
        )

    def _run_protocol_oauth(self, ctx) -> dict:
        from platforms.kiro.browser_oauth import register_with_browser_oauth

        return register_with_browser_oauth(
            proxy=ctx.proxy,
            oauth_provider=ctx.identity.oauth_provider,
            email_hint=ctx.identity.email,
            timeout=resolve_timeout(ctx.extra, ("browser_oauth_timeout", "manual_oauth_timeout"), 300),
            log_fn=ctx.log,
            headless=(ctx.executor_type == "headless"),
            chrome_user_data_dir=ctx.identity.chrome_user_data_dir,
            chrome_cdp_url=ctx.identity.chrome_cdp_url,
        )

    def _build_browser_worker(self, ctx, artifacts):
        """构建浏览器 Worker - """
        from platforms.kiro.playwright_worker import PlaywrightKiroWorker, RuntimeContext
        from pathlib import Path
        from core.registration.helpers import build_before_ids_refresher
        import time

        #
        instance_id = ctx.extra.get("instance_id") or f"kiro_{int(time.time())}"
        output_dir = ctx.extra.get("output_dir")

        runtime = RuntimeContext(
            instance_id=instance_id,
            root_dir=Path(output_dir) if output_dir else Path("./kiro_output"),
            log_fn=ctx.log,
        )

        # 发码前强制刷新快照，避免新验证码被前一次全局快照误判为旧邮件。
        pre_otp_callback = artifacts.before_otp_request_hook or build_before_ids_refresher(
            ctx,
            label="发送验证码前",
            force=True,
        )

        worker = PlaywrightKiroWorker(
            runtime=runtime,
            proxy=ctx.proxy,
            headless=ctx.executor_type == "headless",
            otp_callback=artifacts.otp_callback,
            pre_otp_callback=pre_otp_callback,
        )

        return worker
    
    def _run_browser_worker(self, worker, ctx, artifacts):
        """运行浏览器 Worker，适配不同 Worker 类型"""
        # 
        worker_type = type(worker).__name__
        
        if "Drission" in worker_type:
            # DrissionPage Worker
            return worker.run(
                email=ctx.identity.email or "",
                password=ctx.password or "",
            )
        else:
            # Camoufox Worker (原有)
            return worker.run(
                email=ctx.identity.email or "",
                password=ctx.password or "",
            )

    def build_browser_registration_adapter(self):
        import time
        
        return BrowserRegistrationAdapter(
            result_mapper=lambda ctx, result: self._map_kiro_result(result, oauth_provider=ctx.identity.oauth_provider),
            browser_worker_builder=self._build_browser_worker,
            browser_register_runner=self._run_browser_worker,
            oauth_runner=self._run_protocol_oauth,
            capability=RegistrationCapability(oauth_headless_requires_browser_reuse=True),
            otp_spec=OtpSpec(
                wait_message="等待 AWS 邮箱验证码...",
                success_label="验证码",
                keyword=[  # AWS Builder ID 验证码邮件可能的关键词（时间兜底机制会尝试所有新邮件）
                    "AWS", "Amazon", "aws", "amazon",
                    "verification", "verify", "Verification", "Verify",
                    "code", "Code", "验证码",
                    "Builder ID", "builder id", "builder-id",
                    "security", "Security", "confirmation",
                    "one-time", "OTP", "otp",
                    "signin", "sign-in", "Signin", "SignIn",
                    "noreply", "no-reply",  # AWS 发件人常见前缀
                ],
                timeout=120,
                code_pattern=r"\b\d{6}\b"
            ),
            use_captcha_for_mailbox=True,  # 🔧 修复：添加缺失的 use_captcha_for_mailbox 属性
            use_captcha=False,  # 🔧 临时修复：添加 use_captcha 属性避免错误
        )

    def build_protocol_oauth_adapter(self):
        return ProtocolOAuthAdapter(
            oauth_runner=self._run_protocol_oauth,
            result_mapper=lambda ctx, result: self._map_kiro_result(result, oauth_provider=ctx.identity.oauth_provider),
        )

    def build_protocol_mailbox_adapter(self):
        def _build_worker(ctx, artifacts):
            import importlib
            import sys
            
            # � 强制重载所有 Kiro 相关模块，防止缓存问题
            modules_to_reload = [
                'platforms.kiro.protocol_mailbox',
                'platforms.kiro.core',
                'platforms.kiro.plugin'
            ]
            
            # 先清除模块缓存
            for module_name in modules_to_reload:
                if module_name in sys.modules:
                    try:
                        del sys.modules[module_name]
                        ctx.log(f"  🗑️ 清除模块缓存: {module_name}")
                    except Exception as e:
                        ctx.log(f"  ⚠️ 清除缓存失败 {module_name}: {e}")
            
            # 然后重新导入
            for module_name in modules_to_reload:
                try:
                    importlib.import_module(module_name)
                    ctx.log(f"  🔄 重新导入模块: {module_name}")
                except Exception as e:
                    ctx.log(f"  ⚠️ 重新导入失败 {module_name}: {e}")
            
            from platforms.kiro.protocol_mailbox import KiroProtocolMailboxWorker

            return KiroProtocolMailboxWorker(proxy=ctx.proxy, tag="KIRO", log_fn=ctx.log)

        def _run_worker(worker, ctx, artifacts):
            return worker.run(
                email=ctx.identity.email,
                password=ctx.password,
                name=ctx.extra.get("name", "Kiro User"),
                mail_token=getattr(ctx.identity.mailbox_account, "account_id", "") or None,
                otp_timeout=resolve_timeout(ctx.extra, ("otp_timeout",), 120),
                otp_callback=artifacts.otp_callback,
            )

        return ProtocolMailboxAdapter(
            result_mapper=lambda ctx, result: self._map_kiro_result(result),
            worker_builder=_build_worker,
            register_runner=_run_worker,
            otp_spec=OtpSpec(
                wait_message="等待 Kiro 邮箱验证码...",
                success_label="验证码",
                keyword="Kiro",
                timeout=resolve_timeout(self.config.extra or {}, ("otp_timeout",), 180),
                code_pattern=r"\b\d{6}\b"
            ),
        )

    def check_valid(self, account: Account) -> bool:
        """通过 refreshToken 检测账号是否有效"""
        extra = account.extra or {}
        refresh_token = extra.get("refreshToken", "")
        if not refresh_token:
            return bool(extra.get("accessToken", "") or account.token)
        try:
            from platforms.kiro.switch import refresh_kiro_token
            ok, _ = refresh_kiro_token(
                refresh_token,
                extra.get("clientId", ""),
                extra.get("clientSecret", ""),
            )
            return ok
        except Exception:
            return False

    def get_platform_actions(self) -> list:
        return [
            {"id": "switch_account", "label": "切换到桌面应用", "params": []},
            {"id": "refresh_token", "label": "刷新 Token", "params": []},
            {"id": "get_account_state", "label": "查询账号状态/额度提示", "params": []},
        ]

    def get_desktop_state(self) -> dict:
        from platforms.kiro.switch import get_kiro_desktop_state

        return get_kiro_desktop_state()

    def execute_action(self, action_id: str, account: Account, params: dict) -> dict:
        extra = account.extra or {}

        if action_id == "switch_account":
            from platforms.kiro.switch import (
                get_kiro_portal_state,
                read_current_kiro_account,
                refresh_kiro_token,
                restart_kiro_ide,
                summarize_kiro_usage,
                switch_kiro_account,
                get_kiro_desktop_state,
            )

            access_token = extra.get("accessToken", "") or account.token
            refresh_token = extra.get("refreshToken", "")
            client_id = extra.get("clientId", "")
            client_secret = extra.get("clientSecret", "")
            session_token = extra.get("sessionToken", "")
            profile_arn = extra.get("profileArn", "")
            oauth_provider = (extra.get("oauthProvider", "") or "").strip().lower()
            refresh_result = {"ok": False, "message": "当前账号未提供 refreshToken/clientId/clientSecret，跳过远端刷新校验"}

            if refresh_token and client_id and client_secret:
                ok, result = refresh_kiro_token(refresh_token, client_id, client_secret)
                if ok:
                    access_token = result["accessToken"]
                    refresh_token = result.get("refreshToken", refresh_token)
                    refresh_result = {
                        "ok": True,
                        "expiresIn": result.get("expiresIn", 0),
                        "refreshTokenUpdated": refresh_token != extra.get("refreshToken", ""),
                    }
                else:
                    refresh_result = {"ok": False, "message": result.get("error", "刷新失败")}

            switch_kwargs = {}
            if oauth_provider in ("google", "github"):
                switch_kwargs["auth_method"] = "social"
                switch_kwargs["provider"] = "Google" if oauth_provider == "google" else "GitHub"

            ok, msg = switch_kiro_account(
                access_token=access_token,
                refresh_token=refresh_token,
                client_id=client_id,
                client_secret=client_secret,
                **switch_kwargs,
            )
            if not ok:
                return {"ok": False, "error": msg}

            current = read_current_kiro_account() or {}
            portal_state = get_kiro_portal_state(access_token, session_token, profile_arn=profile_arn) or {}
            usage_summary = summarize_kiro_usage(portal_state)
            restart_ok, restart_msg = restart_kiro_ide()
            return {"ok": True, "data": {
                "message": f"{msg}。{restart_msg}" if restart_ok else msg,
                "access_token": access_token,
                "accessToken": access_token,
                "refreshToken": refresh_token,
                "remote_validation": refresh_result,
                "portal_user": portal_state.get("user_info", {}),
                "usage_limits": portal_state.get("usage_limits", {}),
                "available_subscription_plans": portal_state.get("available_subscription_plans", {}),
                "usage_summary": usage_summary,
                "portal_session": {
                    "has_session_token": bool(session_token),
                    "user_id": portal_state.get("user_id", ""),
                    "profile_arn": portal_state.get("profile_arn", profile_arn),
                    "available": portal_state.get("available", False),
                    "error": portal_state.get("error", ""),
                },
                "local_app_account": {
                    "provider": current.get("provider", ""),
                    "authMethod": current.get("authMethod", ""),
                    "accessTokenPreview": _mask_secret(current.get("accessToken", "")),
                    "matches_target": _kiro_local_matches_target(current, access_token, refresh_token),
                },
                "desktop_app_state": get_kiro_desktop_state(),
                "restart": {"ok": restart_ok, "message": restart_msg},
                "quota_note": "Kiro 可通过 Web Portal 查询订阅、试用与 credits 用量，但依赖 sessionToken 浏览器会话；若缺少会话则只能返回 token 刷新校验结果。",
            }}

        elif action_id == "refresh_token":
            from platforms.kiro.switch import refresh_kiro_token

            refresh_token = extra.get("refreshToken", "")
            client_id = extra.get("clientId", "")
            client_secret = extra.get("clientSecret", "")

            ok, result = refresh_kiro_token(refresh_token, client_id, client_secret)
            if ok:
                new_access = result["accessToken"]
                new_refresh = result.get("refreshToken", refresh_token)
                return {
                    "ok": True,
                    "data": {
                        "access_token": new_access,
                        "accessToken": new_access,
                        "refreshToken": new_refresh,
                    },
                }
            return {"ok": False, "error": result.get("error", "刷新失败")}

        elif action_id == "get_account_state":
            from platforms.kiro.switch import (
                get_kiro_portal_state,
                read_current_kiro_account,
                refresh_kiro_token,
                summarize_kiro_usage,
                get_kiro_desktop_state,
            )

            refresh_token = extra.get("refreshToken", "")
            client_id = extra.get("clientId", "")
            client_secret = extra.get("clientSecret", "")
            session_token = extra.get("sessionToken", "")
            profile_arn = extra.get("profileArn", "")
            current = read_current_kiro_account() or {}
            refresh_state = {"ok": False, "message": "当前账号未提供 refreshToken/clientId/clientSecret，无法执行远端刷新校验"}
            access_token = extra.get("accessToken", "") or account.token
            if refresh_token and client_id and client_secret:
                ok, result = refresh_kiro_token(refresh_token, client_id, client_secret)
                if ok:
                    access_token = result["accessToken"]
                    refresh_state = {"ok": True, "expiresIn": result.get("expiresIn", 0)}
                else:
                    refresh_state = {"ok": False, "message": result.get("error", "刷新失败")}
            portal_state = get_kiro_portal_state(access_token, session_token, profile_arn=profile_arn) or {}
            usage_summary = summarize_kiro_usage(portal_state)
            return {
                "ok": True,
                "data": {
                    "access_token": access_token,
                    "accessToken": access_token,
                    "remote_validation": refresh_state,
                    "portal_user": portal_state.get("user_info", {}),
                    "usage_limits": portal_state.get("usage_limits", {}),
                    "available_subscription_plans": portal_state.get("available_subscription_plans", {}),
                    "usage_summary": usage_summary,
                    "portal_session": {
                        "has_session_token": bool(session_token),
                        "user_id": portal_state.get("user_id", ""),
                        "profile_arn": portal_state.get("profile_arn", profile_arn),
                        "available": portal_state.get("available", False),
                        "error": portal_state.get("error", ""),
                    },
                    "local_app_account": {
                        "provider": current.get("provider", ""),
                        "authMethod": current.get("authMethod", ""),
                        "accessTokenPreview": _mask_secret(current.get("accessToken", "")),
                        "matches_target": _kiro_local_matches_target(current, access_token, refresh_token),
                    },
                    "desktop_app_state": get_kiro_desktop_state(),
                    "quota_note": "Kiro 可通过 Web Portal 查询订阅、试用与 credits 用量，但依赖 sessionToken 浏览器会话；若缺少会话则只能返回 token 刷新校验结果。",
                },
            }

        raise NotImplementedError(f"未知操作: {action_id}")
