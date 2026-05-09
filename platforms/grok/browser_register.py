"""
Grok 浏览器注册 - 使用 drission_worker 的完整适配
直接调用已适配好的 DrissionPage 实现
"""
import sys
from pathlib import Path
from typing import Callable, Optional

# 导入 drission_worker 的完整实现
_IMPORT_ERROR = None
try:
    from .drission_worker import (
        DrissionGrokWorker,
        DrissionRuntimeContext,
        DRISSION_AVAILABLE,
        _DRISSION_IMPORT_ERROR as _DW_ERROR
    )
    if not DRISSION_AVAILABLE:
        _IMPORT_ERROR = f"DrissionPage 在 drission_worker 中导入失败: {_DW_ERROR}"
except ImportError as e1:
    _IMPORT_ERROR = f"Relative import failed: {e1}"
    try:
        from drission_worker import (
            DrissionGrokWorker,
            DrissionRuntimeContext,
            DRISSION_AVAILABLE,
            _DRISSION_IMPORT_ERROR as _DW_ERROR
        )
        if not DRISSION_AVAILABLE:
            _IMPORT_ERROR = f"DrissionPage 在 drission_worker 中导入失败: {_DW_ERROR}"
    except ImportError as e2:
        _IMPORT_ERROR = f"Relative: {e1} | Absolute: {e2}"
        DRISSION_AVAILABLE = False

class DomainRejectedError(RuntimeError):
    """邮箱域名被拒绝异常"""
    pass

class GrokBrowserRegister:
    """Grok 浏览器注册器 - 使用 drission_worker 的完整适配"""
    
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

    def run(self, email: str, password: str) -> dict:
        """运行注册流程 - 使用 drission_worker"""
        if not DRISSION_AVAILABLE:
            error_msg = f"DrissionPage 导入失败: {_IMPORT_ERROR}"
            raise RuntimeError(error_msg)
        
        # 创建运行时上下文
        import tempfile
        from pathlib import Path
        
        temp_dir = Path(tempfile.gettempdir()) / "grok_register"
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        runtime = DrissionRuntimeContext(
            instance_id="grok_register_001",
            root_dir=temp_dir,
            log_fn=self.log
        )
        
        # 创建 Worker
        worker = DrissionGrokWorker(
            runtime=runtime,
            proxy=self.proxy,
            headless=self.headless,
            otp_callback=self.otp_callback
        )
        
        # 运行注册
        self.log("🚀 启动 DrissionPage 注册流程...")
        return worker.run(email=email, password=password)

# 便捷函数
def create_grok_register(
    headless: bool = False,
    proxy: Optional[str] = None,
    otp_callback: Optional[Callable[[], str]] = None,
    log_fn: Callable[[str], None] = print
) -> GrokBrowserRegister:
    """创建 Grok 注册器"""
    return GrokBrowserRegister(
        headless=headless,
        proxy=proxy,
        otp_callback=otp_callback,
        log_fn=log_fn
    )
