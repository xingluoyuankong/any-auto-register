"""Grok (x.ai) 平台插件"""
from core.base_platform import BasePlatform, Account, AccountStatus, RegisterConfig
from core.base_mailbox import BaseMailbox
from core.registration import BrowserRegistrationAdapter, OtpSpec, ProtocolMailboxAdapter, ProtocolOAuthAdapter, RegistrationCapability, RegistrationResult
from core.registration.helpers import resolve_timeout
from core.registry import register


@register
class GrokPlatform(BasePlatform):
    name = "grok"
    display_name = "Grok"
    version = "1.0.0"
    supported_executors = ["protocol", "headless", "headed"]
    supported_identity_modes = ["mailbox"]

    def __init__(self, config: RegisterConfig = None, mailbox: BaseMailbox = None):
        super().__init__(config)
        self.mailbox = mailbox

    def _prepare_registration_password(self, password: str | None) -> str | None:
        return password or ""

    def _map_grok_result(self, result: dict, *, password: str = "") -> RegistrationResult:
        sso_value = result.get("sso", "") or result.get("sso_rw", "")
        
        # 自动保存 SSO 到本地文件
        if sso_value:
            try:
                from pathlib import Path
                sso_dir = Path(__file__).parent.parent.parent.parent / "data" / "grok_sso"
                sso_dir.mkdir(parents=True, exist_ok=True)
                sso_file = sso_dir / "sso_tokens.txt"
                with open(sso_file, "a", encoding="utf-8") as f:
                    f.write(sso_value + "\n")
            except Exception as e:
                pass  # 静默失败，不影响注册流程
        
        return RegistrationResult(
            email=result["email"],
            password=password or result.get("password", ""),
            status=AccountStatus.REGISTERED,
            extra={
                "sso": result.get("sso", ""),
                "sso_rw": result.get("sso_rw", ""),
                "given_name": result.get("given_name", ""),
                "family_name": result.get("family_name", ""),
            },
        )

    def _run_protocol_oauth(self, ctx) -> dict:
        from platforms.grok.browser_oauth import register_with_browser_oauth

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

    def _use_drission_v2(self, ctx) -> bool:
        """检查是否使用 DrissionPage V2"""
        # 默认使用 V2，除非明确禁用
        return bool(ctx.extra.get("use_drission", True))

    def build_browser_registration_adapter(self):
        # 动态获取 ctx 用于判断使用哪个版本
        def _worker_builder(ctx, artifacts):
            use_v2 = self._use_drission_v2(ctx)
            if use_v2:
                ctx.log("[*] 使用浏览器注册 V2 (DrissionPage + TurnstilePatch)")
                from platforms.grok.browser_register_v2 import GrokBrowserRegisterV2
                return GrokBrowserRegisterV2(
                    headless=(ctx.executor_type == "headless"),
                    proxy=ctx.proxy,
                    otp_callback=artifacts.otp_callback,
                    log_fn=ctx.log,
                )
            else:
                ctx.log("[*] 使用浏览器注册 V1 (Camoufox Fixed版)")
                from platforms.grok.browser_register_fixed import GrokBrowserRegisterFixed
                return GrokBrowserRegisterFixed(
                    headless=(ctx.executor_type == "headless"),
                    proxy=ctx.proxy,
                    otp_callback=artifacts.otp_callback,
                    log_fn=ctx.log,
                )

        def _register_runner(worker, ctx, artifacts):
            try:
                return worker.run(
                    email=ctx.identity.email or "",
                    password=ctx.password or "",
                )
            except Exception as e:
                # 检查是否是域名被拒绝错误
                error_msg = str(e).lower()
                from platforms.grok.browser_register_fixed import DomainRejectedError
                if isinstance(e, DomainRejectedError) or "domain" in error_msg and "rejected" in error_msg:
                    from core.registration import IdentityResolutionError
                    raise IdentityResolutionError(f"Grok 邮箱域名被拒绝，请更换邮箱重试: {e}") from e
                raise

        return BrowserRegistrationAdapter(
            result_mapper=lambda ctx, result: self._map_grok_result(result),
            browser_worker_builder=_worker_builder,
            browser_register_runner=_register_runner,
            oauth_runner=self._run_protocol_oauth,
            capability=RegistrationCapability(oauth_allowed_executor_types=("headed",)),
            otp_spec=OtpSpec(wait_message="等待验证码...", code_pattern=None, timeout=120),
        )

    def build_protocol_oauth_adapter(self):
        return ProtocolOAuthAdapter(
            oauth_runner=self._run_protocol_oauth,
            result_mapper=lambda ctx, result: self._map_grok_result(result),
        )

    def build_protocol_mailbox_adapter(self):
        return ProtocolMailboxAdapter(
            result_mapper=lambda ctx, result: self._map_grok_result(result),
            worker_builder=lambda ctx, artifacts: __import__("platforms.grok.protocol_mailbox", fromlist=["GrokProtocolMailboxWorker"]).GrokProtocolMailboxWorker(
                captcha_solver=artifacts.captcha_solver,
                proxy=ctx.proxy,
                log_fn=ctx.log,
            ),
            register_runner=lambda worker, ctx, artifacts: worker.run(
                email=ctx.identity.email,
                password=ctx.password,
                otp_callback=artifacts.otp_callback,
            ),
            otp_spec=OtpSpec(wait_message="等待验证码...", code_pattern=None, timeout=120),
            use_captcha=True,
        )

    def check_valid(self, account: Account) -> bool:
        return bool((account.extra or {}).get("sso"))

    def get_platform_actions(self) -> list:
        return [
            {
                "id": "step1_send_otp",
                "name": "发送OTP验证码",
                "description": "向指定邮箱发送OTP验证码",
                "params": {
                    "email": {"type": "string", "required": True, "description": "邮箱地址"}
                }
            },
            {
                "id": "step2_verify_otp", 
                "name": "验证OTP验证码",
                "description": "验证收到的OTP验证码",
                "params": {
                    "email": {"type": "string", "required": True, "description": "邮箱地址"},
                    "code": {"type": "string", "required": True, "description": "验证码"}
                }
            },
            {
                "id": "step3_signup",
                "name": "完成注册", 
                "description": "使用邮箱、密码和验证码完成注册",
                "params": {
                    "email": {"type": "string", "required": True, "description": "邮箱地址"},
                    "password": {"type": "string", "required": True, "description": "密码"},
                    "code": {"type": "string", "required": True, "description": "验证码"}
                }
            }
        ]

    def execute_action(self, action_id: str, account: Account, params: dict) -> dict:
        from core.base_mailbox import BaseMailbox
        
        # 获取GrokRegister实例
        from .core_fixed import GrokRegister
        grok_register = GrokRegister()
        
        try:
            if action_id == "step1_send_otp":
                email = params.get("email", account.email)
                result = grok_register.step1_send_otp_fixed(email)
                return {"success": result, "message": "OTP发送成功" if result else "OTP发送失败"}
                
            elif action_id == "step2_verify_otp":
                email = params.get("email", account.email)
                code = params.get("code")
                if not code:
                    raise ValueError("缺少验证码参数")
                result = grok_register.step2_verify_otp_fixed(email, code)
                return {"success": result, "message": "OTP验证成功" if result else "OTP验证失败"}
                
            elif action_id == "step3_signup":
                email = params.get("email", account.email)
                password = params.get("password", account.password)
                code = params.get("code")
                if not password or not code:
                    raise ValueError("缺少密码或验证码参数")
                result = grok_register.step3_signup(email, password, code)
                return {"success": bool(result), "message": "注册成功" if result else "注册失败", "data": result}
                
            else:
                raise NotImplementedError(f"未知操作: {action_id}")
                
        except Exception as e:
            return {"success": False, "message": f"操作失败: {str(e)}"}
