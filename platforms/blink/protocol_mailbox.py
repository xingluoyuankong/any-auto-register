"""blink.new 协议邮箱注册 worker。"""
from __future__ import annotations

import re
import time
import random
from typing import Callable, Optional

from platforms.blink.core import BLINK_BASE, BLINK_PRICE_IDS, BlinkRegister, summarize_blink_account_state

# 尝试导入增强版，失败则使用原始版本
try:
    from platforms.blink.core_enhanced import EnhancedBlinkRegister
    ENHANCED_AVAILABLE = True
except ImportError:
    ENHANCED_AVAILABLE = False


class BlinkProtocolMailboxWorker:
    def __init__(self, *, proxy: str | None = None, log_fn: Callable[[str], None] = print, use_browser: bool = True, use_enhanced: bool = True):
        self.proxy = proxy
        self.log = log_fn
        self.use_browser = use_browser
        self.use_enhanced = use_enhanced and ENHANCED_AVAILABLE
        
        # 如果使用增强版
        if self.use_enhanced:
            self.log("[增强] 使用增强版 BlinkRegister (Turnstile 绕过)")
            self.client = EnhancedBlinkRegister(proxy=proxy)
        else:
            self.client = BlinkRegister(proxy=proxy)
        self.client._log = log_fn

    def run(
        self,
        *,
        email: str,
        link_callback: Optional[Callable[[], str]] = None,
    ) -> dict:
        """完整注册流程，返回持久化所需的 Blink 账号字段。"""
        # Step 1: 触发魔法链接邮件
        if self.use_browser:
            # 优先使用浏览器方案绕过 bot 检测
            try:
                from platforms.blink.browser_register import BlinkBrowserProtocolWorker
                self.log("使用浏览器方案发送魔法链接...")
                browser_worker = BlinkBrowserProtocolWorker(proxy=self.proxy, log_fn=self.log)
                browser_result = browser_worker.run(email=email, link_callback=link_callback)

                if browser_result.get("success"):
                    # 浏览器方案成功，提取 tokens 并继续后续步骤
                    self.log("浏览器方案成功，继续后续流程...")
                    tokens = browser_result.get("tokens", {})
                    # 注意：浏览器方案可能无法获取完整的认证流程
                    # 这里需要后续从 tokens 中提取信息完成注册
                    # 暂时返回基本结果
                    return {
                        "success": True,
                        "email": email,
                        "browser_mode": True,
                        "tokens": tokens,
                        "warning": "浏览器方案成功，但可能需要手动完成后续步骤",
                    }
                else:
                    self.log(f"浏览器方案失败: {browser_result.get('error')}")
                    self.log("降级到 API 方案...")
            except Exception as e:
                self.log(f"浏览器方案不可用: {e}")
                self.log("降级到 API 方案...")

        # 降级到 API 方案
        try:
            # 尝试使用增强版方法（如果可用）
            if self.use_enhanced and hasattr(self.client, 'step1_send_magic_link_enhanced'):
                ok = self.client.step1_send_magic_link_enhanced(email)
            else:
                ok = self.client.step1_send_magic_link(email)
            
            if not ok:
                raise RuntimeError("发送魔法链接失败")
                
        except RuntimeError as e:
            if "Bot challenge" in str(e) or "403" in str(e):
                self.log("[!] 检测到 Cloudflare Turnstile 挑战")
                self.log("[!] 建议: 1) 使用更好的代理 2) 增加请求间隔 3) 手动通过浏览器完成")
                
                # 尝试最后的备用方案：延长预热时间后重试
                self.log("[*] 尝试备用方案：延长预热...")
                time.sleep(random.uniform(3.0, 5.0))
                
                if self.use_enhanced and hasattr(self.client, '_advanced_warmup'):
                    self.client._advanced_warmup()
                
                # 再次尝试
                ok = self.client.step1_send_magic_link(email)
                if not ok:
                    raise RuntimeError("发送魔法链接失败: Cloudflare Turnstile 检测")
            else:
                raise

        # Step 2: 等待邮件并提取 token
        if not link_callback:
            raise RuntimeError("link_callback is required")
        self.log("等待魔法链接...")
        raw = link_callback()
        if not raw:
            raise RuntimeError("获取魔法链接超时")

        # otp_callback 可能返回完整 URL 或纯 token
        token = self._extract_token(raw)
        self.log(f"magic_token={token[:16]}...")

        # Step 3: 兑换 customToken
        auth_data = self.client.step2_redeem_magic_link(token, email)
        custom_token = auth_data["customToken"]
        user = auth_data["user"]
        workspace_slug = auth_data.get("workspaceSlug", "")

        # Step 4: Firebase 登录获取 idToken
        firebase_data = self.client.step3_firebase_signin(custom_token)
        id_token = firebase_data["idToken"]
        firebase_refresh_token = firebase_data["refreshToken"]

        # Step 5: 获取 Blink app token
        app_token_data = self.client.step4_exchange_app_token(id_token, workspace_slug=workspace_slug)
        access_token = app_token_data.get("access_token", "")
        refresh_token = app_token_data.get("refresh_token", "")

        # Step 6: 获取 session cookie（浏览器登录用）
        session_token = self.client.step5_get_session_token(id_token, workspace_slug=workspace_slug)

        # Step 7: 创建用户记录
        user_info = self.client.step6_create_user(
            id_token,
            email,
            user_id=user.get("id", ""),
            workspace_slug=workspace_slug,
        )
        workspace_id = user_info.get("active_workspace_id", "")

        # Step 8: 注册后续（积分迁移 + 推荐码）
        post_register = self.client.step7_post_register(
            id_token,
            user_id=user.get("id", ""),
            workspace_id=workspace_id,
            workspace_slug=workspace_slug,
        )

        # Step 9: 拉取一次 session-data，保存归一化套餐/额度摘要
        session_data = self.client.fetch_session_data(
            id_token,
            session_token=session_token,
            workspace_slug=workspace_slug,
        )
        summary = summarize_blink_account_state(session_data, fallback_email=email)
        overview = summary["account_overview"]
        resolved_workspace_id = str(workspace_id or summary.get("workspace_id") or "").strip()
        cashier_url, checkout_session_id = self._maybe_create_checkout_link(
            id_token=id_token,
            session_token=session_token,
            workspace_id=resolved_workspace_id,
            workspace_slug=workspace_slug,
        )
        if cashier_url:
            overview["cashier_url"] = cashier_url
        if checkout_session_id:
            overview["checkout_session_id"] = checkout_session_id

        result = {
            "success": True,
            "email": email,
            "password": "",
            "user_id": user.get("id", ""),
            "id_token": id_token,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "firebase_refresh_token": firebase_refresh_token,
            "session_token": session_token,
            "workspace_slug": workspace_slug,
            "workspace_id": resolved_workspace_id,
            "customer_id": summary.get("customer_id", ""),
            "referral_code": post_register.get("referral_code", "") or summary.get("referral_code", ""),
            "cashier_url": cashier_url,
            "checkout_session_id": checkout_session_id,
            "account_overview": overview,
        }
        self.log(
            f"注册成功: {email} workspace={workspace_slug} "
            f"plan={overview.get('plan_name', 'unknown')} "
            f"billing_limit={overview.get('billing_period_credits_limit', 0)}"
        )
        if cashier_url:
            self.log(f"自动生成支付链接: {cashier_url}")
        return result

    def _maybe_create_checkout_link(
        self,
        *,
        id_token: str,
        session_token: str,
        workspace_id: str,
        workspace_slug: str,
    ) -> tuple[str, str]:
        price_id = str(BLINK_PRICE_IDS.get("pro") or "").strip()
        if not workspace_id:
            self.log("跳过自动生成支付链接: 缺少 workspace_id")
            return "", ""
        if not price_id:
            self.log("跳过自动生成支付链接: 未配置 Blink Pro price_id")
            return "", ""

        cancel_url = (
            f"{BLINK_BASE}/{workspace_slug}?showPricing=true"
            if workspace_slug
            else f"{BLINK_BASE}/?showPricing=true"
        )
        try:
            checkout = self.client.create_checkout(
                id_token,
                price_id=price_id,
                plan_id="pro",
                workspace_id=workspace_id,
                cancel_url=cancel_url,
                session_token=session_token,
                workspace_slug=workspace_slug,
            )
        except Exception as exc:
            self.log(f"自动生成支付链接失败，忽略并继续: {exc}")
            return "", ""

        cashier_url = str(checkout.get("url") or "").strip()
        checkout_session_id = str(checkout.get("sessionId") or "").strip()
        return cashier_url, checkout_session_id

    @staticmethod
    def _extract_token(raw: str) -> str:
        """从完整 URL 或原始字符串中提取 magic_token。"""
        m = re.search(r'magic_token=([a-f0-9]{64})', raw)
        if m:
            return m.group(1)
        # 若直接是 64 位 hex token
        raw = raw.strip()
        if re.fullmatch(r'[a-f0-9]{64}', raw):
            return raw
        raise RuntimeError(f"无法从邮件内容中提取 magic_token: {raw[:200]}")
