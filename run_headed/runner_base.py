"""
通用浏览器注册运行框架
支持所有平台的独立可视浏览器注册流程
特性：详细日志、卡死检测、自动截图、错误分析、逆向分析
"""
import os
import sys
import time
import signal
import argparse
from pathlib import Path
from typing import Optional, Callable

# ── UTF-8 编码修复 (Windows GBK 兼容) ──
os.environ.setdefault("PYTHONUTF8", "1")
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# ── Camoufox 兼容补丁 ──
# Camoufox v0.4.11 需要 ublock_origin addon，但 GFW 阻断 addon 下载
# 打补丁跳过 addon 路径验证
import camoufox.utils as _cu
_cu.confirm_paths = lambda paths: None

# 检查 Camoufox 是否可用，否则使用 Playwright 回退
from run_headed.playwright_wrapper import Camoufox, BROWSER_BACKEND, CAMOUFOX_AVAILABLE
if not CAMOUFOX_AVAILABLE:
    import camoufox.sync_api
    camoufox.sync_api.Camoufox = Camoufox

from run_headed.logger import EnhancedLogger


class DeadlockError(RuntimeError):
    """卡死异常"""
    pass


class BrowserRegistrationRunner:
    """通用浏览器注册运行器"""
    
    def __init__(self, platform_name: str, proxy: str = None, 
                 email: str = None, password: str = None,
                 headless: bool = False, timeout: int = 300):
        self.platform_name = platform_name
        self.proxy = proxy
        self.email = email
        self.password = password
        self.headless = headless
        self.timeout = timeout
        self.logger = EnhancedLogger(platform_name)
        self._stop_requested = False
        self._page = None  # 保留页面引用用于截图
        
        signal.signal(signal.SIGINT, self._handle_sigint)
    
    def _handle_sigint(self, signum, frame):
        self.logger.warn("收到中断信号，正在安全停止...")
        self._stop_requested = True
    
    def check_deadlock(self):
        """检查卡死，如果卡死则终止"""
        if self.logger.is_deadlocked():
            msg = f"检测到卡死! 超过{self.logger._deadlock_timeout}秒无日志!"
            self.logger.error(msg)
            self.logger.capture(self._page, "deadlock")
            raise DeadlockError(msg)
    
    def auto_otp_callback(self) -> Optional[Callable]:
        """
        全自动 Outlook 邮箱验证码回调
        使用 Microsoft Graph API 自动读取验证码
        """
        try:
            import run_headed.outlook_email as oe
            oe._IDX = (oe._IDX + 30) % len(oe._load_accounts())  # 强制每次新邮箱
            from run_headed.outlook_email import OutlookEmailHelper
            helper = OutlookEmailHelper()
            helper._log = self.logger.info
            email = helper.get_next_email()
            self.email = email
            self._email_helper = helper
            
            self.logger.info(f"[Outlook] 使用邮箱: {email}")
            
            def _auto_otp():
                helper.mark_send_time()  # Send Code 已点击，标记此刻
                self.logger.info("[Outlook] 等待验证码(最多300秒)...")
                code = helper.wait_for_code(timeout=300)
                if code:
                    self.logger.success(f"[Outlook] 获取验证码成功: {code}")
                    return code
                # 完全自动 - 超时则报错停止
                raise RuntimeError(f"[Outlook] 验证码等待超时(180s) - 邮箱: {email}")
            
            return _auto_otp
        except Exception as e:
            self.logger.error(f"Outlook 邮箱初始化失败: {e}")
            raise RuntimeError(f"无法获取可用邮箱: {e}")
    
    def _get_otp_callback(self) -> Callable:
        """获取验证码回调 - 全自动，只用 Outlook"""
        return self.auto_otp_callback()
    
    def run_openblocklabs(self):
        """运行 OpenBlockLabs 可视浏览器注册"""
        self.logger.step("启动 OpenBlockLabs 浏览器注册")
        
        try:
            from platforms.openblocklabs.browser_register import OpenBlockLabsBrowserRegister
            
            worker = OpenBlockLabsBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=self._get_otp_callback(),
                log_fn=self.logger.info,
            )
            
            email = self.email
            password = self.password or ""
            
            self.logger.info(f"注册邮箱: {email}")
            self.logger.info(f"代理: {self.proxy or '直连'}")
            self.logger.info(f"模式: {'无头' if self.headless else '可视浏览器'}")
            
            result = worker.run(email=email, password=password)
            
            self.logger.success(f"OpenBlockLabs 注册成功!")
            self.logger.info(f"结果: email={result.get('email')}, wos_session={result.get('wos_session','')[:20]}...")
            return result
            
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error(f"OpenBlockLabs 注册失败", exc=e)
            from run_headed.playwright_wrapper import get_last_page
            page = get_last_page() or self._page
            self.logger.capture(page, "error_state")
            if page:
                try:
                    self.logger.info(f"失败时页面URL: {page.url}")
                    self.logger.info(f"失败时页面标题: {page.title()}")
                    body_text = page.locator("body").inner_text()
                    self.logger.info(f"页面文本(前500字): {body_text[:500]}")
                except Exception:
                    pass
            return None
    
    def run_windsurf(self):
        """运行 Windsurf 可视浏览器注册"""
        self.logger.step("启动 Windsurf 浏览器注册")
        
        try:
            from platforms.windsurf.browser_register import WindsurfBrowserRegister
            
            otp_cb = self._get_otp_callback()
            worker = WindsurfBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
            )
            
            email = self.email
            password = self.password or ""
            
            self.logger.info(f"注册邮箱: {email}")
            
            import random, string
            name = ''.join(random.choices(string.ascii_lowercase, k=5)).capitalize()
            self.logger.info(f"自动生成名字: {name}")
            result = worker.run(email=email, password=password, name=name)
            
            self.logger.success("Windsurf 注册成功!")
            self.logger.info(f"结果: {result}")
            return result
            
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Windsurf 注册失败", exc=e)
            self.logger.capture(self._page, "error")
            return None
    
    def run_trae(self):
        """运行 Trae.ai 可视浏览器注册"""
        self.logger.step("启动 Trae.ai 浏览器注册")
        
        try:
            from platforms.trae.browser_register import TraeBrowserRegister
            
            otp_cb = self._get_otp_callback()
            worker = TraeBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
                extra={},
            )
            
            email = self.email
            password = self.password or ""
            
            self.logger.info(f"注册邮箱: {email}")
            
            result = worker.run(email=email, password=password)
            
            self.logger.success("Trae.ai 注册成功!")
            return result
            
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Trae.ai 注册失败", exc=e)
            self.logger.capture(self._page, "error")
            return None
    
    def run_tavily(self):
        """运行 Tavily 可视浏览器注册 (含魔法链接验证)"""
        self.logger.step("启动 Tavily 浏览器注册")
        
        try:
            from platforms.tavily.browser_register import TavilyBrowserRegister
            
            otp_cb = self._get_otp_callback()
            
            # 魔法链接回调: 从邮箱读取验证链接
            def _verification_link_cb():
                self.logger.info("[Tavily] 等待魔法验证链接...")
                helper = getattr(self, '_email_helper', None)
                if helper:
                    link = helper.wait_for_link(timeout=180)
                    if link:
                        self.logger.success(f"[Tavily] 获取验证链接: {link[:80]}...")
                        return link
                self.logger.error("[Tavily] 无法获取验证链接")
                return None
            
            worker = TavilyBrowserRegister(
                captcha=None,
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                verification_link_callback=_verification_link_cb,
                log_fn=self.logger.info,
            )
            
            email = self.email
            password = self.password or ""
            
            self.logger.info(f"注册邮箱: {email}")
            
            result = worker.run(email=email, password=password)
            
            self.logger.success("Tavily 注册成功!")
            return result
            
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Tavily 注册失败", exc=e)
            self.logger.capture(self._page, "error")
            return None
    
    def run_grok(self):
        """运行 Grok 可视浏览器注册 (Camoufox修复版)"""
        self.logger.step("启动 Grok 浏览器注册 (Camoufox)")
        
        try:
            from platforms.grok.browser_register_fixed import GrokBrowserRegisterFixed
            
            otp_cb = self._get_otp_callback()
            worker = GrokBrowserRegisterFixed(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
            )
            
            email = self.email
            password = self.password or ""
            
            self.logger.info(f"注册邮箱: {email}")
            
            result = worker.run(email=email, password=password)
            
            self.logger.success("Grok 注册成功!")
            return result
            
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Grok 注册失败", exc=e)
            self.logger.capture(self._page, "error")
            return None
    
    def run_blink(self):
        """运行 Blink 浏览器注册"""
        self.logger.step("启动 Blink 浏览器注册")
        try:
            from platforms.blink.browser_register import BlinkBrowserProtocolWorker
            otp_cb = self._get_otp_callback()
            worker = BlinkBrowserProtocolWorker(proxy=self.proxy, log_fn=self.logger.info)
            email = self.email
            self.logger.info(f"注册邮箱: {email}")
            result = worker.run(email=email, link_callback=otp_cb)
            if result.get("success"):
                self.logger.success("Blink 注册成功!")
            else:
                self.logger.error(f"Blink 注册失败: {result.get('error')}")
            return result
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Blink 注册失败", exc=e)
            return None

    def run_kiro(self):
        """运行 Kiro 浏览器注册"""
        self.logger.step("启动 Kiro 浏览器注册")
        try:
            from platforms.kiro.browser_register import KiroBrowserRegister
            otp_cb = self._get_otp_callback()
            worker = KiroBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
            )
            email = self.email
            password = self.password or ""
            self.logger.info(f"注册邮箱: {email}")
            result = worker.run(email=email, password=password)
            self.logger.success("Kiro 注册成功!")
            return result
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Kiro 注册失败", exc=e)
            return None

    def run_chatgpt(self):
        """运行 ChatGPT 浏览器注册"""
        self.logger.step("启动 ChatGPT 浏览器注册")
        try:
            from platforms.chatgpt.browser_register import ChatGPTBrowserRegister
            otp_cb = self._get_otp_callback()
            worker = ChatGPTBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
            )
            email = self.email
            password = self.password or ""
            self.logger.info(f"注册邮箱: {email}")
            result = worker.run(email=email, password=password)
            self.logger.success("ChatGPT 注册成功!")
            return result
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("ChatGPT 注册失败", exc=e)
            return None

    def run_cursor(self):
        """运行 Cursor 浏览器注册"""
        self.logger.step("启动 Cursor 浏览器注册")
        try:
            from platforms.cursor.browser_register import CursorBrowserRegister
            otp_cb = self._get_otp_callback()
            worker = CursorBrowserRegister(
                headless=self.headless,
                proxy=self.proxy,
                otp_callback=otp_cb,
                log_fn=self.logger.info,
            )
            email = self.email
            password = self.password or ""
            self.logger.info(f"注册邮箱: {email}")
            result = worker.run(email=email, password=password)
            self.logger.success("Cursor 注册成功!")
            return result
        except DeadlockError:
            self.logger.error("卡死终止")
            return None
        except Exception as e:
            self.logger.error("Cursor 注册失败", exc=e)
            return None

    def run(self) -> dict:
        """根据平台名运行对应的注册流程"""
        from run_headed.playwright_wrapper import get_browser_backend
        self.logger.info(f"浏览器后端: {get_browser_backend()}")
        
        platform_runners = {
            "openblocklabs": self.run_openblocklabs,
            "windsurf": self.run_windsurf,
            "trae": self.run_trae,
            "tavily": self.run_tavily,
            "grok": self.run_grok,
            "blink": self.run_blink,
            "kiro": self.run_kiro,
            "chatgpt": self.run_chatgpt,
            "cursor": self.run_cursor,
        }
        
        runner = platform_runners.get(self.platform_name)
        if not runner:
            self.logger.error(f"不支持的平台: {self.platform_name}")
            self.logger.info(f"支持的平台: {list(platform_runners.keys())}")
            return None
        
        start = time.time()
        result = runner()
        elapsed = time.time() - start
        
        self.logger.print_summary()
        self.logger.stop_monitor()
        
        return result


def main():
    parser = argparse.ArgumentParser(description="Any-Auto-Register 可视浏览器独立运行器")
    parser.add_argument("--platform", "-p", required=True, 
                       choices=["openblocklabs", "windsurf", "trae", "tavily", "grok", 
                                "blink", "kiro", "chatgpt", "cursor"],
                       help="目标平台")
    parser.add_argument("--proxy", help="代理地址 (如 http://user:pass@ip:port)")
    parser.add_argument("--email", help="注册邮箱 (不提供则自动生成)")
    parser.add_argument("--password", help="注册密码 (不提供则自动生成/留空)")
    parser.add_argument("--headless", action="store_true", help="无头模式 (默认可视)")
    parser.add_argument("--timeout", type=int, default=300, help="总超时秒数 (默认300)")
    
    args = parser.parse_args()
    
    runner = BrowserRegistrationRunner(
        platform_name=args.platform,
        proxy=args.proxy,
        email=args.email,
        password=args.password,
        headless=args.headless,
        timeout=args.timeout,
    )
    
    result = runner.run()
    
    if result:
        print(f"\n[OK] {args.platform} 注册成功!")
        sys.exit(0)
    else:
        print(f"\n[FAIL] {args.platform} 注册失败! 查看日志: {runner.logger.log_file}")
        sys.exit(1)


if __name__ == "__main__":
    main()
