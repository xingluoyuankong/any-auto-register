"""Cursor 平台插件"""
import logging
from core.base_platform import BasePlatform, Account, AccountStatus, RegisterConfig
from core.base_mailbox import BaseMailbox
from core.registration import BrowserRegistrationAdapter, OtpSpec, ProtocolMailboxAdapter, ProtocolOAuthAdapter, RegistrationCapability, RegistrationResult
from core.registration.helpers import resolve_timeout
from core.registry import register
from platforms.cursor.core import UA, CURSOR

logger = logging.getLogger(__name__)


def _mask_secret(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 12:
        return value
    return f"{value[:6]}...{value[-4:]}"


@register
class CursorPlatform(BasePlatform):
    name = "cursor"
    display_name = "Cursor"
    version = "1.0.0"
    supported_executors = ["protocol", "headless", "headed", "headed2"]
    supported_identity_modes = ["mailbox"]
    protocol_captcha_order = ("2captcha", "capsolver", "auto")

    # Declarative capabilities
    capabilities = [
        "switch_desktop",        # Switch to desktop app (via storage.json)
        "visual_switch_desktop", # Visual auto-login desktop app (via automation)
        "query_state",           # Query account state/quota
        "generate_link",         # Generate trial link
    ]

    def __init__(self, config: RegisterConfig = None, mailbox: BaseMailbox = None):
        super().__init__(config)
        self.mailbox = mailbox

    def _prepare_registration_password(self, password: str | None) -> str | None:
        return password

    def _map_mailbox_result(self, result: dict) -> RegistrationResult:
        return RegistrationResult(
            email=result["email"],
            password=result.get("password", ""),
            token=result.get("token", ""),
            status=AccountStatus.REGISTERED,
        )

    def _map_oauth_result(self, result: dict) -> RegistrationResult:
        return RegistrationResult(
            email=result["email"],
            password="",
            token=result.get("token", ""),
            status=AccountStatus.REGISTERED,
            extra={"user_info": result.get("user_info", {})},
        )

    def _run_browser_oauth(self, ctx) -> dict:
        from platforms.cursor.browser_oauth import register_with_browser_oauth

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
        """构建浏览器 Worker，支持 DrissionPage / Camoufox / Flow2 并列分流。"""
        browser_flow = str(ctx.extra.get("browser_flow") or "").strip().lower()
        use_browser_flow2 = bool(ctx.extra.get("use_browser_flow2")) or browser_flow in {"flow2", "browser_flow2", "visual2", "camoufox2"}
        use_drission = ctx.extra.get("use_drission", True)

        if ctx.executor_type == "headed2":
            use_browser_flow2 = True

        if use_browser_flow2:
            from platforms.cursor.browser_register2 import CursorBrowserRegisterFlow2
            ctx.log("  🚀 使用 Cursor 可视浏览器注册流程2 (Camoufox + localhost callback / Trae风格)")
            return CursorBrowserRegisterFlow2(
                captcha=artifacts.captcha_solver,
                headless=False,
                proxy=ctx.proxy,
                otp_callback=artifacts.otp_callback,
                phone_callback=artifacts.phone_callback,
                log_fn=ctx.log,
            )
        
        if use_drission:
            try:
                from platforms.cursor.drission_worker import DrissionCursorWorker, DrissionRuntimeContext
                from pathlib import Path
                import time
                
                # 从 extra 获取或生成 instance_id 和 output_dir
                instance_id = ctx.extra.get("instance_id") or f"cursor_{int(time.time())}"
                output_dir = ctx.extra.get("output_dir")
                
                runtime = DrissionRuntimeContext(
                    instance_id=instance_id,
                    root_dir=Path(output_dir) if output_dir else Path("./cursor_output"),
                    log_fn=ctx.log,
                )
                
                worker = DrissionCursorWorker(
                    runtime=runtime,
                    proxy=ctx.proxy,
                    headless=(ctx.executor_type == "headless"),
                    otp_callback=artifacts.otp_callback,
                    phone_callback=artifacts.phone_callback,
                    captcha_solver=artifacts.captcha_solver,
                )
                ctx.log("  🚀 使用 DrissionPage Worker (高性能浏览器)")
                return worker
            except Exception as e:
                ctx.log(f"  ⚠️ DrissionPage 初始化失败: {e}，回退到 Camoufox")
        
        # 回退到 Camoufox 旧流程
        from platforms.cursor.browser_register import CursorBrowserRegister
        ctx.log("  🚀 使用 Cursor 可视浏览器注册流程1 (Camoufox 原流程)")
        return CursorBrowserRegister(
            captcha=artifacts.captcha_solver,
            headless=(ctx.executor_type == "headless"),
            proxy=ctx.proxy,
            otp_callback=artifacts.otp_callback,
            phone_callback=artifacts.phone_callback,
            log_fn=ctx.log,
        )
    
    def _run_browser_worker(self, worker, ctx, artifacts):
        """运行浏览器 Worker，适配不同 Worker 类型"""
        # 检测 Worker 类型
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
            result_mapper=lambda ctx, result: self._map_oauth_result(result) if ctx.identity.identity_provider == "oauth_browser" else self._map_mailbox_result(result),
            browser_worker_builder=self._build_browser_worker,
            browser_register_runner=self._run_browser_worker,
            oauth_runner=self._run_browser_oauth,
            capability=RegistrationCapability(oauth_headless_requires_browser_reuse=True),
            otp_spec=OtpSpec(
                wait_message="等待 Cursor 邮箱验证码...",
                success_label="验证码",
                keyword="",
                timeout=120,
                code_pattern=None
            ),
            use_captcha_for_mailbox=False,  # browser_register.py 有内置 Turnstile 处理，不需要外部验证码
        )

    def build_protocol_oauth_adapter(self):
        return ProtocolOAuthAdapter(
            oauth_runner=self._run_browser_oauth,
            result_mapper=lambda ctx, result: self._map_oauth_result(result),
        )

    def build_protocol_mailbox_adapter(self):
        return ProtocolMailboxAdapter(
            result_mapper=lambda ctx, result: self._map_mailbox_result(result),
            worker_builder=lambda ctx, artifacts: __import__("platforms.cursor.protocol_mailbox", fromlist=["CursorProtocolMailboxWorker"]).CursorProtocolMailboxWorker(
                proxy=ctx.proxy,
                log_fn=ctx.log,
            ),
            register_runner=lambda worker, ctx, artifacts: worker.run(
                email=ctx.identity.email,
                password=ctx.password,
                otp_callback=artifacts.otp_callback,
                captcha_solver=artifacts.captcha_solver,
            ),
            otp_spec=OtpSpec(
                wait_message="等待 Cursor 邮箱验证码...",
                success_label="验证码",
                keyword="",
                timeout=120,
                code_pattern=None
            ),
            use_captcha=True,
        )

    def check_valid(self, account: Account) -> bool:
        from curl_cffi import requests as curl_req
        try:
            r = curl_req.get(
                f"{CURSOR}/api/auth/me",
                headers={"Cookie": f"WorkosCursorSessionToken={account.token}",
                         "user-agent": UA},
                impersonate="chrome124", timeout=15,
            )
            return r.status_code == 200
        except Exception:
            return False

    def get_platform_actions(self) -> list:
        """返回平台支持的操作列表"""
        return [
            {"id": "switch_account", "label": "切换到桌面应用", "params": []},
            {"id": "switch_with_browser_refresh", "label": "浏览器刷新Token并切换(解决认证错误)", "params": [
                {"name": "headless", "label": "无头模式(后台运行)", "type": "boolean", "default": False, "required": False}
            ]},
            {"id": "get_account_state", "label": "查询账号状态/额度提示", "params": []},
            {"id": "generate_trial_link", "label": "生成 7 天 Pro 链接", "params": []},
        ]

    def get_desktop_state(self) -> dict:
        from platforms.cursor.switch import get_cursor_desktop_state

        return get_cursor_desktop_state()

    def execute_action(self, action_id: str, account: Account, params: dict) -> dict:
        """执行平台操作"""
        if action_id == "switch_account":
            from platforms.cursor.switch import (
                get_cursor_billing_info,
                get_cursor_usage,
                get_cursor_user_info,
                has_cursor_valid_payment_method,
                read_current_cursor_account,
                restart_cursor_ide,
                summarize_cursor_usage,
                switch_cursor_account,
                get_cursor_desktop_state,
            )
            
            token = account.token
            email = account.email
            account_id = getattr(account, 'id', 'N/A')
            
            # 调试：记录传入的账号信息
            debug_info = {
                "account_id": account_id,
                "account_email": email,
                "account_token_preview": token[:60] + "..." if token else None,
            }
            
            if not token:
                return {"ok": False, "error": "账号缺少 token"}
            
            # 验证 token 与账号是否匹配
            try:
                user_info = get_cursor_user_info(token)
                if user_info:
                    token_email = user_info.get('email', 'N/A')
                    debug_info["token_actual_email"] = token_email
                    debug_info["token_matches_account"] = (token_email == email)
                    if token_email != email:
                        debug_info["warning"] = f"Token邮箱({token_email}) ≠ 账号邮箱({email})"
                else:
                    debug_info["warning"] = "无法获取 Token 对应的用户信息"
            except Exception as e:
                debug_info["token_validation_error"] = str(e)
            
            # 使用原始的switch_cursor_account函数 - 单账号完美方案
            try:
                from platforms.cursor.switch import switch_cursor_account
                
                # 调用原始切换函数，传入正确的邮箱
                ok, msg, details = switch_cursor_account(token, email=email, auto_restart=True, ensure_closed=True)
                
                if ok:
                    return {
                        "ok": True, 
                        "message": f"✅ 切换成功！当前账号: {account.email}",
                        "details": {
                            "switch_success": True,
                            "account_email": account.email,
                            "token_preview": token[:50] + "..." if token else None,
                            "message": "已成功切换到指定账号"
                        }
                    }
                else:
                    # 切换失败，检查是否是认证错误（token过期/无效）
                    is_auth_error = any(kw in msg.lower() for kw in ["auth", "authentication", "token", "expired", "invalid", "认证"])
                    
                    if is_auth_error or details.get("hack_error") or details.get("config_updated") is False:
                        print(f"\n⚠️ 直接切换失败（可能是Token无效），尝试使用浏览器OAuth刷新Token...")
                        print("=" * 60)
                        
                        try:
                            from platforms.cursor.browser_oauth import register_with_browser_oauth
                            
                            # 使用浏览器OAuth登录获取新token
                            oauth_result = register_with_browser_oauth(
                                email_hint=email,
                                timeout=180,
                                headless=False  # 显示浏览器让用户操作
                            )
                            
                            if oauth_result and oauth_result.get("token"):
                                new_token = oauth_result["token"]
                                print(f"✅ 通过浏览器OAuth获取到新Token: {new_token[:50]}...")
                                
                                # 更新账号的token
                                try:
                                    account.token = new_token
                                except:
                                    pass
                                
                                # 用新token再次尝试切换，传入正确的邮箱
                                ok2, msg2, details2 = switch_cursor_account(new_token, email=email, auto_restart=True, ensure_closed=True)
                                
                                if ok2:
                                    return {
                                        "ok": True,
                                        "message": f"✅ 浏览器OAuth刷新Token并切换成功！当前账号: {email}",
                                        "details": {
                                            "switch_success": True,
                                            "token_refreshed": True,
                                            "new_token_preview": new_token[:50] + "...",
                                            "account_email": email,
                                        }
                                    }
                                else:
                                    return {
                                        "ok": False,
                                        "error": f"获取新Token成功但切换失败: {msg2}",
                                        "details": {"oauth": oauth_result, "switch": details2}
                                    }
                            else:
                                return {"ok": False, "error": "浏览器OAuth未能获取新Token", "details": oauth_result}
                                
                        except Exception as oauth_err:
                            print(f"❌ 浏览器OAuth刷新失败: {oauth_err}")
                            # 返回原始的切换失败错误
                            return {"ok": False, "error": msg, "details": details, "oauth_error": str(oauth_err)}
                    else:
                        # 不是认证错误，直接返回失败
                        return {"ok": False, "error": msg, "details": details}
                    
            except Exception as e:
                return {"ok": False, "error": f"切换失败: {e}"}
        
        elif action_id == "switch_with_browser_refresh":
            """浏览器刷新Token并切换 - 解决认证错误问题"""
            from platforms.cursor.browser_refresh_token import refresh_token_with_browser
            from platforms.cursor.switch import switch_cursor_account
            
            email = account.email
            headless = params.get("headless", False)
            
            try:
                print(f"🔄 开始浏览器刷新Token流程: {email}")
                print("=" * 60)
                print("即将打开浏览器，请完成登录以获取新的有效Token")
                print("=" * 60)
                
                # 1. 使用浏览器刷新Token
                refresh_result = refresh_token_with_browser(
                    email=email,
                    password="",  # 不自动填密码，让用户在浏览器中操作
                    headless=headless,
                    timeout=180  # 3分钟超时
                )
                
                if not refresh_result.get("success"):
                    return {
                        "ok": False, 
                        "error": "浏览器刷新Token失败，未能获取新Token",
                        "details": refresh_result
                    }
                
                new_token = refresh_result.get("token", "")
                print(f"\n✅ 获取到新Token: {new_token[:50]}...")
                
                # 2. 更新账号的token（如果工具支持）
                try:
                    account.token = new_token
                    # 这里可以调用保存账号的方法
                except:
                    pass  # 如果无法保存，至少本次切换会使用新token
                
                # 3. 使用新token切换
                ok, msg, details = switch_cursor_account(new_token, auto_restart=True, ensure_closed=True)
                
                if ok:
                    return {
                        "ok": True,
                        "message": f"✅ 浏览器刷新Token并切换成功！当前账号: {email}",
                        "details": {
                            "refresh_success": True,
                            "switch_success": True,
                            "new_token_preview": new_token[:50] + "...",
                            "account_email": email,
                            "config_updated": refresh_result.get("config_updated", False),
                        }
                    }
                else:
                    return {
                        "ok": False,
                        "error": f"Token刷新成功但切换失败: {msg}",
                        "details": {"refresh": refresh_result, "switch": details}
                    }
                    
            except Exception as e:
                import traceback
                traceback.print_exc()
                return {"ok": False, "error": f"浏览器刷新流程失败: {e}"}
        
        elif action_id in {"get_user_info", "get_account_state"}:
            from platforms.cursor.switch import (
                get_cursor_billing_info,
                get_cursor_usage,
                get_cursor_user_info,
                has_cursor_valid_payment_method,
                read_current_cursor_account,
                summarize_cursor_usage,
                get_cursor_desktop_state,
            )
            
            token = account.token
            if not token:
                return {"ok": False, "error": "账号缺少 token"}
            
            user_info = get_cursor_user_info(token)
            if user_info:
                billing_info = get_cursor_billing_info(token) or {}
                has_payment_method = has_cursor_valid_payment_method(token)
                usage_info = get_cursor_usage(token, user_info.get("sub", "")) or {}
                usage_summary = summarize_cursor_usage(usage_info)
                current = read_current_cursor_account() or {}
                return {
                    "ok": True,
                    "data": {
                        "valid": True,
                        "remote_user": user_info,
                        "billing_info": billing_info,
                        "has_valid_payment_method": has_payment_method,
                        "trial_eligible": billing_info.get("trialEligible"),
                        "trial_length_days": billing_info.get("trialLengthDays"),
                        "membership_type": billing_info.get("membershipType") or billing_info.get("individualMembershipType", ""),
                        "usage_info": usage_info,
                        "usage_summary": usage_summary,
                        "local_app_account": {
                            "token_preview": _mask_secret(current.get("token", "")),
                            "matches_target": current.get("token") == token if current.get("token") else False,
                        },
                        "desktop_app_state": get_cursor_desktop_state(),
                        "quota_note": "Cursor 可查询 usage，但部分账号只返回已用量；maxRequestUsage/maxTokenUsage 可能为空，无法保证总能计算剩余额度。",
                    },
                }
            return {"ok": False, "error": "获取用户信息失败"}

        elif action_id == "generate_trial_link":
            from platforms.cursor.switch import generate_cursor_checkout_link, get_cursor_billing_info

            token = account.token
            if not token:
                return {"ok": False, "error": "账号缺少 token"}

            billing_info = get_cursor_billing_info(token) or {}
            checkout_url = generate_cursor_checkout_link(
                token,
                tier="pro",
                allow_trial=True,
                allow_automatic_payment=False,
                yearly=False,
            )
            if not checkout_url:
                return {"ok": False, "error": "生成 7 天 Pro 链接失败"}
            return {
                "ok": True,
                "data": {
                    "url": checkout_url,
                    "message": "7 天 Cursor Pro 试用链接已生成",
                    "billing_info": billing_info,
                    "trial_eligible": billing_info.get("trialEligible"),
                    "trial_length_days": billing_info.get("trialLengthDays"),
                },
            }
        
        elif action_id == "visual_switch_desktop":
            """可视切换到桌面应用 - 使用 V2 版本真正自动完成登录"""
            from platforms.cursor.desktop_automation_v2 import CursorAutoLoginV2
            from platforms.cursor.switch import get_cursor_user_info, switch_cursor_account

            email = account.email
            token = account.token

            if not email:
                return {"ok": False, "error": "可视自动登录需要邮箱地址"}

            # 第1步：先写入 token（如果提供）
            if token:
                ok, msg, details = switch_cursor_account(token, auto_restart=False, auto_login=False)
                if not ok:
                    return {"ok": False, "error": f"写入 token 失败: {msg}"}

            # 创建验证码回调函数
            def otp_callback():
                """从邮箱获取验证码"""
                try:
                    from core.base_mailbox import GptMailMailbox
                    mailbox = GptMailMailbox()
                    account_info = mailbox.get_email()
                    if account_info.email == email:
                        return mailbox.wait_for_code(
                            sender_contains="cursor",
                            subject_contains="verification",
                            timeout=120
                        )
                except Exception as e:
                    print(f"GPTMail 获取验证码失败: {e}")
                return None

            # 执行 V2 版本可视化自动登录
            self.log(f"启动 Cursor V2 可视化自动登录: {email}")
            automation = CursorAutoLoginV2(
                email=email,
                token=token,
                otp_callback=otp_callback,
                log_fn=self.log
            )

            result = automation.run_auto_login()

            if result["success"]:
                # 验证登录结果
                user_info = get_cursor_user_info(token) if token else None
                return {
                    "ok": True,
                    "message": "✅ 已成功自动登录到 Cursor 桌面应用",
                    "data": {
                        "email": email,
                        "user_info": user_info,
                        "auto_login_details": result,
                    }
                }
            else:
                return {
                    "ok": False,
                    "error": f"可视自动登录失败: {result.get('error', '未知错误')}",
                    "data": {
                        "email": email,
                        "auto_login_details": result,
                        "suggestion": "请确保已安装依赖: pip install pyautogui pywin32 psutil",
                        "manual_fallback": "可以手动点击 Cursor 的 Log In 按钮完成登录",
                    }
                }
        
        raise NotImplementedError(f"未知操作: {action_id}")
