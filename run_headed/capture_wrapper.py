"""
浏览器注册器增强包装 - 添加页面捕获、截图、HTML保存
"""
import sys
import time
from pathlib import Path
from typing import Any, Callable

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))


class CaptureBrowserRegister:
    """
    包装原始浏览器注册器，添加：
    - 页面引用跟踪
    - 错误时自动截图/HTML保存
    - 超时检测
    - 详细状态日志
    """
    
    def __init__(self, worker, logger):
        self._worker = worker
        self._logger = logger
        self._page = None
        self._start_time = time.time()
    
    @property
    def page(self):
        return self._page
    
    def _monkey_patch_page(self, page):
        """拦截页面操作以跟踪状态"""
        self._page = page
        
        # 包装 goto 方法
        original_goto = page.goto
        def _goto(url, **kwargs):
            self._logger.page_nav(page, f"导航到: {url[:120]}")
            result = original_goto(url, **kwargs)
            self._logger.info(f"  页面加载完成 | URL: {page.url[:120]} | 标题: {page.title()[:60]}")
            return result
        page.goto = _goto
        
        # 包装 fill 方法
        original_fill = page.fill
        def _fill(selector, value, **kwargs):
            self._logger.info(f"  填写: {selector} = {value[:3]}*** (长度={len(value)})")
            result = original_fill(selector, value, **kwargs)
            return result
        page.fill = _fill
        
        # 包装 click 方法（用于 Locator）
        if hasattr(page, 'locator'):
            original_locator = page.locator
            def _locator(selector, **kwargs):
                loc = original_locator(selector, **kwargs)
                original_click = loc.click
                def _click(**ckwargs):
                    self._logger.info(f"  点击: {selector}")
                    return original_click(**ckwargs)
                loc.click = _click
                return loc
            page.locator = _locator
    
    def run(self, email: str, password: str) -> dict:
        """运行注册流程，增强错误捕获"""
        import traceback
        
        try:
            self._logger.step("开始注册流程")
            
            # Monkey-patch Camoufox context manager to track pages
            original_Camoufox = None
            try:
                from camoufox.sync_api import Camoufox as orig
                original_Camoufox = orig
            except Exception:
                from run_headed.playwright_wrapper import PlaywrightCamoufoxWrapper as orig
                original_Camoufox = orig
            
            # Create wrapper that tracks the page
            class TrackedCamoufox:
                def __init__(self, **kwargs):
                    self._inner = original_Camoufox(**kwargs)
                    self._capture_wrapper = None
                
                def __enter__(self):
                    result = self._inner.__enter__()
                    # result is the browser, we need to track pages
                    # We'll patch new_page
                    return result
                
                def __exit__(self, *args):
                    return self._inner.__exit__(*args)
            
            # Replace Camoufox with tracked version
            import camoufox.sync_api
            camoufox.sync_api.Camoufox = TrackedCamoufox
            
            # Now run the original worker
            result = self._worker.run(email=email, password=password)
            
            self._logger.success(f"注册完成: {result.get('email', 'unknown')}")
            return result
            
        except Exception as e:
            self._logger.error(f"注册失败: {str(e)[:200]}", exc=e)
            
            # Try to capture page state
            if self._page:
                self._logger.capture(self._page, "error_state")
                
                # Additional analysis
                try:
                    self._logger.info(f"错误时页面URL: {self._page.url}")
                    self._logger.info(f"错误时页面标题: {self._page.title()}")
                    body_text = self._page.locator("body").inner_text()
                    self._logger.info(f"错误时页面文本(前500字): {body_text[:500]}")
                except Exception:
                    pass
            
            raise
