"""
Blink 协议邮箱增强版 - 集成 Turnstile 绕过
"""

import asyncio
import random
import time
from typing import Optional, Callable

# 导入增强版注册器
from .core_enhanced import EnhancedBlinkRegister
from .core import BlinkRegister, _as_text, extract_blink_account_context


class EnhancedBlinkProtocolMailbox:
    """增强版 Blink 协议邮箱 - 处理 Turnstile 挑战"""
    
    def __init__(
        self,
        email: str,
        password: str,
        proxy: Optional[str] = None,
        on_status: Optional[Callable[[str], None]] = None,
        turnstile_solver: Optional[str] = "browser"  # browser, service, or None
    ):
        self.email = email
        self.password = password  # 对于 Blink 是 token
        self.proxy = proxy
        self.on_status = on_status or print
        self.turnstile_solver = turnstile_solver
        
        self.register: Optional[EnhancedBlinkRegister] = None
        self.session_data: dict = {}
        
    async def register_account(self) -> dict:
        """
        注册 Blink 账号 - 增强版流程
        
        流程:
        1. 初始化增强注册器
        2. 尝试发送魔法链接
        3. 如遇到 Turnstile，自动解决
        4. 等待邮件并提取验证链接
        5. 完成注册流程
        """
        self.on_status("初始化增强版注册器...")
        
        # 创建增强注册器
        self.register = EnhancedBlinkRegister(
            proxy=self.proxy,
            turnstile_token=None  # 将自动获取
        )
        self.register._log = self.on_status
        
        try:
            # Step 1: 发送魔法链接
            self.on_status("Step 1: 发送魔法链接...")
            
            # 使用增强版方法
            success = self.register.step1_send_magic_link_enhanced(self.email)
            
            if not success:
                raise RuntimeError("发送魔法链接失败")
            
            self.on_status("✅ 魔法链接发送成功，等待邮件...")
            
            # Step 2: 等待并获取魔法链接
            magic_link = await self._wait_for_magic_link(timeout=180)
            
            if not magic_link:
                raise RuntimeError("等待魔法链接超时")
            
            # Step 3: 兑换魔法链接
            self.on_status("Step 3: 兑换魔法链接...")
            token_data = self.register.step2_redeem_magic_link(magic_link, self.email)
            
            custom_token = token_data.get("customToken")
            if not custom_token:
                raise RuntimeError("未获取到 customToken")
            
            # Step 4: Firebase 登录
            self.on_status("Step 4: Firebase 认证...")
            firebase_data = self.register.step3_firebase_signin(custom_token)
            
            id_token = firebase_data.get("idToken")
            user_id = firebase_data.get("localId")
            
            if not id_token:
                raise RuntimeError("Firebase 登录失败")
            
            # Step 5: 交换 Blink Token
            self.on_status("Step 5: 交换 Blink Token...")
            app_tokens = self.register.step4_exchange_app_token(id_token)
            
            access_token = app_tokens.get("access_token")
            refresh_token = app_tokens.get("refresh_token")
            
            # Step 6: 获取 Session
            self.on_status("Step 6: 获取 Session...")
            session_token = self.register.step5_get_session_token(id_token)
            
            # Step 7: 创建用户
            self.on_status("Step 7: 创建用户记录...")
            user_data = self.register.step6_create_user(
                id_token,
                self.email,
                user_id=user_id
            )
            
            workspace_id = user_data.get("workspace_id", "")
            
            # Step 8: 注册后操作
            self.on_status("Step 8: 完成注册...")
            post_data = self.register.step7_post_register(
                id_token,
                user_id=user_id,
                workspace_id=workspace_id
            )
            
            # 收集结果
            result = {
                "email": self.email,
                "id_token": id_token,
                "access_token": access_token,
                "refresh_token": refresh_token,
                "firebase_refresh_token": firebase_data.get("refreshToken"),
                "session_token": session_token,
                "user_id": user_id,
                "workspace_id": workspace_id,
                "referral_code": post_data.get("referral_code"),
                "success": True
            }
            
            self.on_status("✅ Blink 注册完成!")
            return result
            
        except Exception as e:
            self.on_status(f"❌ 注册失败: {e}")
            raise
    
    async def _wait_for_magic_link(self, timeout: int = 180) -> Optional[str]:
        """等待并获取魔法链接"""
        self.on_status(f"等待魔法链接 (最多 {timeout}s)...")
        
        # 这里需要集成邮箱检查
        # 简化版本 - 实际应检查邮箱
        
        start_time = time.time()
        check_interval = 5
        
        while time.time() - start_time < timeout:
            remaining = int(timeout - (time.time() - start_time))
            self.on_status(f"⏳ 等待中... {remaining}s 剩余")
            
            # 模拟邮箱检查
            # 实际实现应调用邮箱 API
            await asyncio.sleep(check_interval)
            
            # 模拟: 假设我们获取到了链接
            # 这里应该调用邮箱检查逻辑
            
        return None
    
    async def check_email(self) -> list:
        """检查邮箱中的 Blink 邮件"""
        # 集成邮箱 API
        return []
    
    def get_account_context(self) -> dict:
        """获取账号上下文"""
        return {
            "email": self.email,
            "session_data": self.session_data,
            "proxy": self.proxy
        }


# 快速注册函数
async def quick_register_blink(
    email: str,
    proxy: Optional[str] = None,
    on_status: Optional[Callable[[str], None]] = None
) -> dict:
    """
    快速注册 Blink 账号
    
    Args:
        email: 注册邮箱
        proxy: 代理地址
        on_status: 状态回调
    
    Returns:
        账号信息字典
    """
    mailbox = EnhancedBlinkProtocolMailbox(
        email=email,
        password="",  # Blink 使用魔法链接
        proxy=proxy,
        on_status=on_status
    )
    
    return await mailbox.register_account()
