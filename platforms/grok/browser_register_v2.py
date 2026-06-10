"""
Grok (x.ai) 浏览器注册流程 V2 - DrissionPage 优化版
适配 any-auto-register 架构，集成 TurnstilePatch 扩展

相比 V1 的改进：
1. 使用 DrissionPage 替代 Camoufox，更底层的 CDP 控制
2. 自动注入 TurnstilePatch 扩展绕过 Cloudflare
3. 域质量追踪，智能跳过被拒绝的邮箱域名
4. 多阶段状态监控，更好的错误恢复
5. 保留 V1 的接口兼容性
"""
import os
import time
from pathlib import Path
from typing import Callable, Optional

from platforms.grok.browser_register import DomainRejectedError
from platforms.grok.drission_worker import (
    DrissionGrokWorker,
    DrissionRuntimeContext,
    DRISSION_AVAILABLE,
)


class GrokBrowserRegisterV2:
    """
    Grok 浏览器注册 V2 - DrissionPage 实现
    保持与 V1 相同的接口，内部使用优化后的 DrissionWorker
    """

    def __init__(
        self,
        *,
        headless: bool,
        proxy: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        log_fn: Callable[[str], None] = print,
    ):
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.log = log_fn

        # 创建运行时上下文
        cache_root = Path(os.environ.get("TEMP", "/tmp")) / "grok_drission_runtime"
        self.runtime = DrissionRuntimeContext(
            instance_id=f"grok_{int(time.time())}",
            root_dir=cache_root,
            log_fn=log_fn,
        )

        self._worker: Optional[DrissionGrokWorker] = None

    def _check_dependencies(self) -> None:
        """检查依赖是否满足"""
        if not DRISSION_AVAILABLE:
            import sys
            from platforms.grok.drission_worker import _DRISSION_IMPORT_ERROR
            error_msg = (
                f"DrissionPage 未安装。\n"
                f"Python: {sys.executable}\n"
                f"导入错误: {_DRISSION_IMPORT_ERROR}\n"
                f"请执行: {sys.executable} -m pip install DrissionPage"
            )
            raise RuntimeError(error_msg)

    def run(self, email: str, password: str) -> dict:
        """
        执行注册流程

        Args:
            email: 邮箱地址
            password: 密码

        Returns:
            dict: 包含 email, password, sso, sso_rw
        """
        self._check_dependencies()

        self.log("[*] Grok 注册 V2 (DrissionPage) 启动")

        # 创建 Worker
        self._worker = DrissionGrokWorker(
            runtime=self.runtime,
            proxy=self.proxy,
            headless=self.headless,
            otp_callback=self.otp_callback,
        )

        try:
            # 执行注册
            result = self._worker.run(email, password)

            self.log(f"[*] 注册成功: {email}")
            return {
                "email": result["email"],
                "password": result["password"],
                "sso": result["sso"],
                "sso_rw": result.get("sso_rw", ""),
                "given_name": result.get("given_name", ""),
                "family_name": result.get("family_name", ""),
            }

        except Exception as e:
            error_msg = str(e)
            self.log(f"[!] 注册失败: {error_msg}")
            # 如果是域名被拒绝，抛出 DomainRejectedError
            if "DOMAIN_REJECTED" in error_msg or ("domain" in error_msg.lower() and "rejected" in error_msg.lower()):
                raise DomainRejectedError(error_msg) from e
            raise


# 保持与 V1 相同的类名导出，便于切换
def create_browser_register(*args, **kwargs) -> GrokBrowserRegisterV2:
    """工厂函数，创建浏览器注册实例"""
    return GrokBrowserRegisterV2(*args, **kwargs)
