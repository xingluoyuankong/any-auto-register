"""
Grok 浏览器注册 - DrissionPage  Worker (优化版)
基于 grok-register-main 的最佳实践适配到 any-auto-register 架构

核心优化：
1. Chrome 扩展自动注入 (TurnstilePatch)
2. 域质量追踪 (Domain Quality Tracking)
3. 智能退避策略 (Smart Backoff)
4. 多阶段注册流程可视化
5. SSO Cookie 精准捕获
"""
from __future__ import annotations

import json
import logging
import os
import random
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event, Lock, Thread
from typing import Any, Callable, Optional, Tuple

# DrissionPage 导入
_DRISSION_IMPORT_ERROR = None
try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSION_AVAILABLE = True
except ImportError as e:
    _DRISSION_IMPORT_ERROR = str(e)
    DRISSION_AVAILABLE = False
    import logging
    logging.getLogger(__name__).warning(f"DrissionPage 导入失败: {e}")

# 常量定义 (来自 grok-register-main 的最佳实践)
BROWSER_RESTART_DELAY_SECONDS = 0.35
WAIT_SHORT_SECONDS = 0.8
WAIT_MEDIUM_SECONDS = 1.5
WAIT_LONG_SECONDS = 3.0
TURNSTILE_WAIT_SECONDS = 6.0
COOKIE_POLL_INTERVAL_SECONDS = 3.0
EMAIL_PAGE_TIMEOUT_SECONDS = 30
CODE_PAGE_TIMEOUT_SECONDS = 35
PROFILE_PAGE_TIMEOUT_SECONDS = 24
SSO_WAIT_TIMEOUT_SECONDS = 90
DOMAIN_COOLDOWN_SECONDS = 20 * 60


@dataclass
class DrissionRuntimeContext:
    """运行时上下文 - 适配 any-auto-register 架构"""
    instance_id: str
    root_dir: Path
    logs_dir: Path = field(init=False)
    cache_dir: Path = field(init=False)
    errors_dir: Path = field(init=False)
    browser_cache_root: Path = field(init=False)
    log_fn: Callable[[str], None] = print

    def __post_init__(self) -> None:
        self.root_dir = Path(self.root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir = self.root_dir / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir = self.root_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.errors_dir = self.cache_dir / "errors"
        self.errors_dir.mkdir(parents=True, exist_ok=True)
        self.browser_cache_root = self.cache_dir / "browser"
        self.browser_cache_root.mkdir(parents=True, exist_ok=True)

    def log(self, message: str) -> None:
        self.log_fn(message)


class DomainQualityTracker:
    """邮箱域名质量追踪器 - 来自 grok-register-main"""

    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path
        self._cache: dict[str, dict] = {}
        self._lock = Lock()
        self._load()

    def _load(self) -> None:
        if self.storage_path and self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self._cache = data.get('domains', {})
            except Exception:
                pass

    def _save(self) -> None:
        if not self.storage_path:
            return
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump({'domains': self._cache, 'updated_at': time.time()}, f)
        except Exception:
            pass

    def get_record(self, domain: str) -> dict[str, Any]:
        """获取域名记录"""
        domain = domain.lower().strip()
        now = time.time()
        with self._lock:
            entry = self._cache.get(domain, {})
            cooling_until = float(entry.get('cooling_until', 0))
            return {
                'domain': domain,
                'reject_count': int(entry.get('reject_count', 0)),
                'is_cooling': cooling_until > now,
                'remaining_cooldown_seconds': max(0.0, cooling_until - now),
                'last_rejected_at': entry.get('last_rejected_at', ''),
            }

    def mark_rejected(self, domain: str, email: str = '') -> dict[str, Any]:
        """标记域名被拒绝"""
        domain = domain.lower().strip()
        now_ts = time.time()
        now_iso = time.strftime('%Y-%m-%d %H:%M:%S')

        with self._lock:
            entry = self._cache.setdefault(domain, {})
            entry['reject_count'] = int(entry.get('reject_count', 0)) + 1
            entry['cooling_until'] = now_ts + DOMAIN_COOLDOWN_SECONDS
            entry['last_rejected_at'] = now_iso
            entry['last_email'] = email
            entry['domain'] = domain
            self._save()
            return dict(entry)

    def is_domain_usable(self, domain: str, threshold: int = 2) -> Tuple[bool, dict]:
        """检查域名是否可用"""
        record = self.get_record(domain)
        if record['is_cooling']:
            return False, record
        if record['reject_count'] >= threshold:
            return False, record
        return True, record


class TurnstileExtensionManager:
    """TurnstilePatch Chrome 扩展管理器"""

    EXTENSION_SOURCE = """
// Turnstile Patcher - 完整版修复 MouseEvent.screenX/screenY
try {
    (function() {
        'use strict';
        
        function getRandomInt(min, max) {
            return Math.floor(Math.random() * (max - min + 1)) + min;
        }
        
        // 生成随机的屏幕坐标
        let screenX = getRandomInt(800, 1200);
        let screenY = getRandomInt(400, 600);
        
        // 覆盖 MouseEvent 的 screenX/screenY
        Object.defineProperty(MouseEvent.prototype, 'screenX', {
            get: function() { return screenX; },
            configurable: true
        });
        
        Object.defineProperty(MouseEvent.prototype, 'screenY', {
            get: function() { return screenY; },
            configurable: true
        });
        
        // 同时覆盖 clientX/clientY 增加真实性
        Object.defineProperty(MouseEvent.prototype, 'clientX', {
            get: function() { return screenX - getRandomInt(50, 150); },
            configurable: true
        });
        
        Object.defineProperty(MouseEvent.prototype, 'clientY', {
            get: function() { return screenY - getRandomInt(50, 150); },
            configurable: true
        });
        
        console.log('[TurnstilePatch] MouseEvent patched successfully');
    })();
} catch(e) {
    console.error('[TurnstilePatch] Error:', e);
}
"""

    MANIFEST_SOURCE = {
        "manifest_version": 3,
        "name": "Turnstile Patcher",
        "version": "2.1",
        "content_scripts": [
            {
                "js": ["./script.js"],
                "matches": ["<all_urls>"],
                "run_at": "document_start",
                "all_frames": True,
                "world": "MAIN"
            }
        ]
    }

    def __init__(self, cache_dir: Path):
        self.extension_dir = cache_dir / "turnstile_patch"
        self._ensure_extension()

    def _ensure_extension(self) -> None:
        """确保扩展文件存在"""
        self.extension_dir.mkdir(parents=True, exist_ok=True)

        # script.js
        script_path = self.extension_dir / "script.js"
        if not script_path.exists():
            script_path.write_text(self.EXTENSION_SOURCE, encoding='utf-8')

        # manifest.json
        manifest_path = self.extension_dir / "manifest.json"
        if not manifest_path.exists():
            manifest_path.write_text(
                json.dumps(self.MANIFEST_SOURCE, indent=2),
                encoding='utf-8'
            )

    def get_extension_path(self) -> str:
        return str(self.extension_dir.absolute())


class DrissionGrokWorker:
    """
    Grok 注册 Worker - DrissionPage 实现
    适配 any-auto-register 的 BrowserRegistrationAdapter 架构
    """

    SIGNUP_URL = "https://accounts.x.ai/sign-up?redirect=grok-com"

    def __init__(
        self,
        runtime: DrissionRuntimeContext,
        proxy: Optional[str] = None,
        headless: bool = True,
        otp_callback: Optional[Callable[[], str]] = None,
    ):
        self.runtime = runtime
        self.proxy = proxy
        self.headless = headless
        self.otp_callback = otp_callback

        # 浏览器实例
        self.browser: Optional[Any] = None
        self.page: Optional[Any] = None
        self._chrome_temp_dir: str = ""
        self._browser_pid: Optional[int] = None

        # 扩展管理
        self.extension_mgr = TurnstileExtensionManager(runtime.cache_dir)

        # 域质量追踪
        self.domain_tracker = DomainQualityTracker(
            storage_path=runtime.cache_dir / "domain_quality.json"
        )

        # 状态追踪
        self._last_sso_values: set = set()

    def _detect_browser_path(self) -> str:
        """自动检测浏览器路径"""
        import platform

        if platform.system() == "Windows":
            candidates = [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
            ]
            for candidate in candidates:
                if os.path.isfile(candidate):
                    self.runtime.log(f"[*] 检测到浏览器: {candidate}")
                    return candidate

        elif platform.system() == "Linux":
            import glob
            # 优先使用 Playwright Chromium
            pw_chromes = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
            if pw_chromes:
                return pw_chromes[0]
            for candidate in ["/usr/bin/chromium-browser", "/usr/bin/chromium", "/usr/bin/google-chrome"]:
                if os.path.isfile(candidate):
                    return candidate

        return ""

    def _allocate_debug_port(self) -> int:
        """分配调试端口"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)
            return sock.getsockname()[1]

    def _create_browser_options(self) -> Any:
        """创建浏览器选项"""
        if not DRISSION_AVAILABLE:
            raise RuntimeError("DrissionPage 未安装")

        options = ChromiumOptions()

        # 尝试使用增强的浏览器配置
        try:
            from core.browser.enhanced_browser_config import enhance_drissionpage_options
            options = enhance_drissionpage_options(
                options, 
                self.runtime.cache_dir, 
                platform_name="grok",
                proxy=self.proxy
            )
            self.runtime.log("[*] 已应用增强的浏览器配置")
        except ImportError:
            self.runtime.log("[!] 增强浏览器配置不可用，使用默认配置")
            # 回退到原始配置
            self._apply_basic_options(options)

        # 关键：加载 TurnstilePatch 扩展
        ext_path = self.extension_mgr.get_extension_path()
        options.add_extension(ext_path)
        self.runtime.log(f"[*] 已加载 TurnstilePatch 扩展: {ext_path}")

        # 浏览器路径
        browser_path = self._detect_browser_path()
        if browser_path:
            options.set_browser_path(browser_path)

        # 临时用户数据目录
        self._chrome_temp_dir = tempfile.mkdtemp(
            prefix=f"chrome_grok_",
            dir=str(self.runtime.browser_cache_root)
        )
        options.set_user_data_path(self._chrome_temp_dir)

        # 调试端口
        debug_port = self._allocate_debug_port()
        options.set_local_port(debug_port)

        return options
    
    def _apply_basic_options(self, options) -> None:
        """应用基础浏览器选项"""
        # 基础参数
        options.set_argument("--no-sandbox")
        options.set_argument("--disable-gpu")
        options.set_argument("--disable-dev-shm-usage")
        options.set_argument("--disable-software-rasterizer")
        options.set_argument("--disable-background-networking")
        options.set_argument("--disable-default-apps")
        options.set_argument("--disable-renderer-backgrounding")
        options.set_argument("--disable-popup-blocking")
        options.set_timeouts(base=1)

        # 无头模式
        if self.headless:
            options.set_argument("--headless=new")

        # 代理
        if self.proxy:
            options.set_proxy(self.proxy)

    def start_browser(self) -> Tuple[Any, Any]:
        """启动浏览器"""
        self.runtime.log("[*] 正在启动浏览器...")

        options = self._create_browser_options()
        self.browser = Chromium(options)
        self._browser_pid = getattr(self.browser, "process_id", None)

        tabs = self.browser.get_tabs()
        self.page = tabs[-1] if tabs else self.browser.new_tab()

        self.runtime.log("[*] 浏览器启动成功")
        return self.browser, self.page

    def stop_browser(self) -> None:
        """停止浏览器"""
        if self.browser:
            try:
                self.browser.quit()
            except Exception:
                pass

        # 强制清理 PID
        if self._browser_pid:
            try:
                if os.name == "nt":
                    subprocess.run(
                        ["taskkill", "/PID", str(self._browser_pid), "/T", "/F"],
                        capture_output=True, check=False
                    )
                else:
                    os.kill(self._browser_pid, 9)
            except Exception:
                pass

        self.browser = None
        self.page = None
        self._browser_pid = None

        # 清理临时目录
        if self._chrome_temp_dir and os.path.isdir(self._chrome_temp_dir):
            try:
                shutil.rmtree(self._chrome_temp_dir, ignore_errors=True)
            except Exception:
                pass
        self._chrome_temp_dir = ""

    def restart_browser(self) -> None:
        """重启浏览器"""
        self.stop_browser()
        time.sleep(BROWSER_RESTART_DELAY_SECONDS + random.uniform(0.05, 0.25))
        self.start_browser()

    def _has_email_form(self) -> bool:
        """检查是否存在邮箱输入表单"""
        try:
            return bool(self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                return !!Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
            """))
        except Exception:
            return False

    def _has_verify_form(self) -> bool:
        """检查是否存在验证码表单"""
        try:
            return bool(self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                const single = Array.from(document.querySelectorAll('input[data-input-otp="true"], input[name="code"], input[autocomplete="one-time-code"]')).find(isVisible);
                if (single) return true;
                const boxes = Array.from(document.querySelectorAll('input')).filter((n) => isVisible(n) && (n.maxLength === 1 || n.getAttribute('inputmode') === 'numeric'));
                return boxes.length >= 4;
            """))
        except Exception:
            return False

    def _has_profile_form(self) -> bool:
        """检查是否存在资料填写表单"""
        try:
            return bool(self.page.run_js("""
                const givenInput = document.querySelector('input[data-testid="givenName"], input[name="givenName"], input[autocomplete="given-name"]');
                const familyInput = document.querySelector('input[data-testid="familyName"], input[name="familyName"], input[autocomplete="family-name"]');
                const passwordInput = document.querySelector('input[data-testid="password"], input[name="password"], input[type="password"]');
                return !!(givenInput && familyInput && passwordInput);
            """))
        except Exception:
            return False

    def _click_email_signup_button(self, timeout: int = 10) -> bool:
        """点击"使用邮箱注册"按钮"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self._has_email_form():
                    return True

                clicked = self.page.run_js("""
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                        const rect = node.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    }
                    const candidates = Array.from(document.querySelectorAll('button, a, [role="button"]'));
                    const target = candidates.find((node) => {
                        if (!isVisible(node) || node.disabled || node.getAttribute('aria-disabled') === 'true') return false;
                        const text = (node.innerText || node.textContent || '').replace(/\s+/g, '').toLowerCase();
                        return text.includes('使用邮箱注册') || text.includes('signupwithemail') || text.includes('signupemail') || text.includes('continuewithemail') || text.includes('email');
                    });
                    if (!target) return false;
                    target.click();
                    return true;
                """)

                if clicked:
                    time.sleep(WAIT_SHORT_SECONDS)
                    if self._has_email_form() or self._has_verify_form() or self._has_profile_form():
                        return True
            except PageDisconnectedError:
                self.restart_browser()
            except Exception:
                pass
            time.sleep(0.5)
        return False

    def _get_turnstile_token(self) -> Optional[str]:
        """获取 Turnstile 令牌 - 修复DOM结构定位问题，检测页面跳转"""
        self.runtime.log("[*] 开始获取 Turnstile token...")
        
        # 记录初始URL，检测页面跳转
        initial_url = self.page.url
        
        # 首先等待 turnstile 对象可用
        for i in range(30):
            try:
                has_turnstile = self.page.run_js("return typeof turnstile !== 'undefined'")
                if has_turnstile:
                    self.runtime.log(f"[*] Turnstile 对象已加载 (等待 {i*0.5}s)")
                    break
            except Exception:
                pass
            time.sleep(0.5)
        else:
            self.runtime.log("[!] Turnstile 对象加载超时")
            return None
        
        # 尝试重置
        try:
            self.page.run_js("try { turnstile.reset() } catch(e) { }")
        except Exception:
            pass

        # 等待并获取 token - 最多点击3次，避免页面跳转后继续循环
        click_attempts = 0
        max_click_attempts = 3
        
        for i in range(30):
            try:
                # 检测页面是否跳转
                current_url = self.page.url
                if current_url != initial_url:
                    self.runtime.log(f"[*] 页面已跳转: {initial_url} -> {current_url}")
                    # 页面跳转后，尝试从新页面获取token
                    res = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                    if res:
                        self.runtime.log(f"[*] 从新页面获取到 Turnstile token")
                        return res
                    # 如果新页面没有turnstile，可能已经验证成功
                    self.runtime.log(f"[*] 页面跳转后无Turnstile，可能已验证成功")
                    return "skip"  # 返回特殊值表示跳过
                
                # 尝试直接获取
                res = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                if res:
                    self.runtime.log(f"[*] 成功获取 Turnstile token (尝试 {i+1} 次)")
                    return res

                # 限制点击次数，避免页面跳转后继续点击
                if click_attempts >= max_click_attempts:
                    self.runtime.log(f"[*] 已点击 {max_click_attempts} 次，等待页面响应...")
                    time.sleep(2)
                    continue

                # 方法1: 使用 DrissionPage 的 Shadow DOM API 访问 Turnstile iframe
                try:
                    cf_input = self.page.ele("@name=cf-turnstile-response", timeout=1)
                    if cf_input:
                        parent = cf_input.parent(timeout=1)
                        if parent and hasattr(parent, 'shadow_root'):
                            iframe = parent.shadow_root.ele("tag:iframe", timeout=1)
                            if iframe:
                                iframe.run_js("window.dtp = 1; Object.defineProperty(MouseEvent.prototype, 'screenX', { value: 900 }); Object.defineProperty(MouseEvent.prototype, 'screenY', { value: 500 });")
                                body = iframe.ele("tag:body", timeout=1)
                                if body and hasattr(body, 'shadow_root'):
                                    checkbox = body.shadow_root.ele("tag:input", timeout=1)
                                    if checkbox:
                                        checkbox.click()
                                        click_attempts += 1
                                        self.runtime.log(f"[*] 已点击 Turnstile 验证框 (方法1, 第{click_attempts}次)")
                except Exception as e:
                    self.runtime.log(f"[Debug] 方法1失败: {e}")
                    pass

                # 方法2: 使用 JavaScript 直接点击 iframe 内的 checkbox
                try:
                    self.page.run_js("""
                        const iframes = document.querySelectorAll('iframe');
                        for (const iframe of iframes) {
                            if (iframe.src && iframe.src.includes('challenges.cloudflare.com')) {
                                try {
                                    const rect = iframe.getBoundingClientRect();
                                    if (rect.width > 0 && rect.height > 0) {
                                        const x = rect.left + rect.width / 2;
                                        const y = rect.top + rect.height / 2;
                                        const mouseEvent = new MouseEvent('click', {
                                            bubbles: true,
                                            cancelable: true,
                                            view: window,
                                            clientX: x,
                                            clientY: y,
                                            screenX: x + 100,
                                            screenY: y + 100
                                        });
                                        iframe.dispatchEvent(mouseEvent);
                                    }
                                } catch(e) {}
                            }
                        }
                    """)
                    self.runtime.log(f"[*] 已尝试 JS 点击 iframe (方法2)")
                except Exception as e:
                    self.runtime.log(f"[Debug] 方法2失败: {e}")
                    pass

                # 方法3: 查找所有可能的 checkbox 并点击
                try:
                    clicked = self.page.run_js("""
                        const checkboxes = document.querySelectorAll('input[type="checkbox"], input[role="checkbox"]');
                        for (const cb of checkboxes) {
                            if (!cb.checked && cb.offsetParent !== null) {
                                cb.click();
                                return true;
                            }
                        }
                        return false;
                    """)
                    if clicked:
                        click_attempts += 1
                        self.runtime.log(f"[*] 已点击 checkbox (方法3, 第{click_attempts}次)")
                except Exception as e:
                    self.runtime.log(f"[Debug] 方法3失败: {e}")
                    pass
                    
            except Exception as e:
                self.runtime.log(f"[Debug] 获取 token 失败: {e}")
                pass
            
            time.sleep(1)
        
        self.runtime.log("[!] 获取 Turnstile token 超时")
        return None

    def open_signup_page(self, max_retries: int = 3) -> None:
        """打开注册页面"""
        self.runtime.log("[*] 正在加载注册页面...")

        for attempt in range(max_retries):
            try:
                self.page.get(self.SIGNUP_URL)
            except Exception as exc:
                self.runtime.log(f"[!] 页面加载失败: {exc}")
                time.sleep(WAIT_MEDIUM_SECONDS)
                continue

            time.sleep(WAIT_MEDIUM_SECONDS)

            if self._has_email_form():
                self.runtime.log("[*] 邮箱表单已就绪")
                return

            # 尝试点击邮箱注册按钮
            if self._click_email_signup_button(timeout=4):
                time.sleep(WAIT_SHORT_SECONDS)
                if self._has_email_form():
                    self.runtime.log("[*] 邮箱表单已就绪 (通过按钮点击)")
                    return

            # 检测异常状态
            if self._has_verify_form() or self._has_profile_form():
                self.runtime.log("[!] 检测到异常页面状态，重启浏览器...")

            self.restart_browser()
            time.sleep(WAIT_MEDIUM_SECONDS)

        raise Exception(f"注册页面加载失败，已重试 {max_retries} 次")

    def submit_email(self, email: str) -> bool:
        """提交邮箱"""
        # 检查域质量
        domain = email.split('@')[-1].lower()
        usable, record = self.domain_tracker.is_domain_usable(domain)

        if not usable:
            if record['is_cooling']:
                self.runtime.log(f"[!] 域名 {domain} 正在冷却中 (剩余 {record['remaining_cooldown_seconds']:.0f} 秒)")
            else:
                self.runtime.log(f"[!] 域名 {domain} 历史拒绝次数过多 ({record['reject_count']} 次)")
            return False

        self.runtime.log(f"[*] 使用邮箱: {email}")

        # 填写邮箱
        fill_deadline = time.time() + 20
        while time.time() < fill_deadline:
            try:
                filled = self.page.run_js("""
                    const email = arguments[0];
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                        const rect = node.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    }
                    const input = Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
                    if (!input) return 'not-ready';
                    input.focus();
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                    if (nativeSetter) nativeSetter.call(input, email); else input.value = email;
                    input.dispatchEvent(new Event('input', { bubbles: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true }));
                    return 'filled';
                """, email)

                if filled == "filled":
                    break
            except Exception:
                pass
            time.sleep(0.5)
        else:
            self.runtime.log("[!] 填写邮箱超时")
            return False

        # 检查 Turnstile 状态
        turnstile_state = self.page.run_js("""
            const challengeInput = document.querySelector('input[name="cf-turnstile-response"]');
            if (!challengeInput) return 'not-found';
            return challengeInput.value ? 'ready' : 'pending';
        """)

        if turnstile_state == "pending":
            self.runtime.log("[*] 等待 Turnstile 验证...")
            ts_token = self._get_turnstile_token()
            if ts_token:
                self.page.run_js(
                    "arguments[0].value = arguments[1]",
                    self.page.ele('@name=cf-turnstile-response'),
                    ts_token
                )
                self.runtime.log("[*] Turnstile 验证完成")
                time.sleep(TURNSTILE_WAIT_SECONDS)  # 等待 PoW 令牌

        # 点击提交按钮
        clicked = self.page.run_js("""
            const buttons = Array.from(document.querySelectorAll('button'));
            const submitBtn = buttons.find((n) => {
                const text = (n.innerText || n.textContent || '').replace(/\s+/g, '');
                const t = text.toLowerCase();
                return text === '注册' || text.includes('注册') || t.includes('signup') || t.includes('sign up') || t.includes('next') || t.includes('继续');
            });
            if (!submitBtn || submitBtn.disabled || submitBtn.getAttribute('aria-disabled') === 'true') return false;
            submitBtn.click();
            return true;
        """)

        if clicked:
            time.sleep(WAIT_LONG_SECONDS)

            # 检测拒绝
            rejection = self.page.run_js("""
                const bodyText = document.body.innerText;
                if (bodyText.includes('已被拒绝') || bodyText.includes('rejected') || bodyText.includes('使用其他邮箱')) {
                    return 'rejected';
                }
                return '';
            """)

            if rejection == "rejected":
                self.domain_tracker.mark_rejected(domain, email)
                self.runtime.log(f"[!] 邮箱域名 {domain} 被拒绝")
                return False

            # 检查是否进入验证码页面
            current_url = self.page.url
            if "verify" in current_url.lower() or "code" in current_url.lower() or self._has_verify_form():
                self.runtime.log("[*] 成功进入验证码页面")
                return True

            # 检查是否被限速
            if self.page.run_js("return document.body.innerText.includes('Too many requests')"):
                raise Exception("Rate limited (429)")

        return False

    def fill_verification_code(self, code: str) -> bool:
        """填写验证码"""
        clean_code = re.sub(r"[^A-Z0-9]", "", code.upper())
        self.runtime.log(f"[*] 填写验证码: {clean_code}")

        deadline = time.time() + CODE_PAGE_TIMEOUT_SECONDS
        while time.time() < deadline:
            try:
                result = self.page.run_js("""
                    const code = arguments[0];
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0' && node.getBoundingClientRect().width > 0;
                    }
                    function setVal(input, val) {
                        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                        if (setter) setter.call(input, val); else input.value = val;
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                    }
                    const single = Array.from(document.querySelectorAll('input[data-input-otp="true"], input[name="code"], input[autocomplete="one-time-code"]')).find(isVisible);
                    if (single) {
                        single.focus();
                        setVal(single, code);
                        return 'filled';
                    }
                    const boxes = Array.from(document.querySelectorAll('input')).filter((n) => isVisible(n) && (n.maxLength === 1 || n.getAttribute('inputmode') === 'numeric'));
                    if (boxes.length >= code.length) {
                        for (let i = 0; i < code.length; i++) setVal(boxes[i], code[i]);
                        return 'filled';
                    }
                    return 'not-ready';
                """, clean_code)

                if result == "filled":
                    time.sleep(WAIT_MEDIUM_SECONDS)

                    if self._has_profile_form():
                        return True

                    # 点击验证按钮
                    self.page.run_js("""
                        const btn = Array.from(document.querySelectorAll('button')).find((n) =>
                            n.innerText.includes('验证') || n.innerText.includes('Verify') || n.innerText.includes('Next')
                        );
                        if (btn) btn.click();
                    """)
                    time.sleep(WAIT_MEDIUM_SECONDS)
                    return True

            except Exception:
                pass

            if self._has_profile_form():
                return True

            time.sleep(WAIT_SHORT_SECONDS)

        return False

    def fill_profile(self, password: Optional[str] = None) -> dict:
        """填写个人资料 - 完全复制 grok-register-main 的实现"""
        given_name = "Neo"
        family_name = "Lin"
        final_password = password or ("N" + secrets.token_hex(4) + "!a7#" + secrets.token_urlsafe(6))

        self.runtime.log(f"[*] 填写资料: {given_name} {family_name}")

        deadline = time.time() + PROFILE_PAGE_TIMEOUT_SECONDS
        while time.time() < deadline:
            filled = self.page.run_js("""
const gn = arguments[0], fn = arguments[1], pw = arguments[2];
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0' && node.getBoundingClientRect().width > 0;
}
function setInput(sel, val) {
    const el = Array.from(document.querySelectorAll(sel)).find((n) => isVisible(n) && !n.disabled);
    if (!el) return false;
    const s = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
    if (s) s.call(el, val); else el.value = val;
    el.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
}
const r1 = setInput('input[name="givenName"], input[data-testid="givenName"]', gn);
const r2 = setInput('input[name="familyName"], input[data-testid="familyName"]', fn);
const r3 = setInput('input[name="password"], input[type="password"]', pw);
return r1 && r2 && r3 ? 'filled' : 'not-ready';
            """, given_name, family_name, final_password)

            if filled == "filled":
                self.runtime.log("[*] 资料已填写")
                time.sleep(WAIT_SHORT_SECONDS)

                ts_state = self.page.run_js("const c = document.querySelector('input[name=\"cf-turnstile-response\"]'); return c ? (c.value ? 'ready' : 'pending') : 'not-found'")
                if ts_state == "pending":
                    self.runtime.log("[*] 正在处理资料页面 Turnstile...")
                    ts = self._get_turnstile_token()
                    if ts and ts != "skip":
                        self.page.run_js("const c = document.querySelector('input[name=\"cf-turnstile-response\"]'); c.value = arguments[0]; c.dispatchEvent(new Event('change', { bubbles: true }));", ts)
                    elif ts == "skip":
                        self.runtime.log("[*] Turnstile 已通过（页面跳转），跳过token注入")
                    else:
                        self.runtime.log("[!] Turnstile token 获取失败，尝试继续提交...")

                time.sleep(WAIT_LONG_SECONDS)
                self.runtime.log("[*] 正在通过 ele 寻找提交按钮...")
                btn = (
                    self.page.ele('@@type=submit', timeout=2)
                    or self.page.ele('text:完成')
                    or self.page.ele('text:Finish')
                    or self.page.ele('text:Create')
                    or self.page.ele('text:Sign up')
                )

                if btn:
                    try:
                        btn.wait.enabled(timeout=5)
                        btn.click(timeout=3)
                        self.runtime.log(f"[*] 已成功点击提交按钮: {btn.text[:20]}")
                    except Exception as exc:
                        self.runtime.log(f"[Warn] 原生点击异常: {exc}，尝试使用 JS 强制点击...")
                        self.page.run_js("arguments[0].click()", btn)
                else:
                    self.runtime.log("[*] ele 未能直接命中按钮，开始深度扫描...")
                    clicked_by_js = self.page.run_js("""
const btns = Array.from(document.querySelectorAll('button, a, [role="button"]'));
const target = btns.find((b) => {
    const t = (b.innerText || b.textContent || '').replace(/\s+/g, '').toLowerCase();
    return t.includes('完成') || t.includes('finish') || t.includes('createaccount') || t.includes('signup') || t.includes('create');
});
if (target) {
    target.click();
    return true;
}
return false;
                    """)
                    if clicked_by_js:
                        self.runtime.log("[*] 已通过 JS 全局扫描成功触发点击")
                    else:
                        self.runtime.log("[!] 无法找到任何可用的提交按钮，可能页面加载异常或被拦截")

                self.runtime.log(f"[*] 已填写资料并尝试提交: {given_name} {family_name}，下一步等待 Cookie...")
                return {
                    "given_name": given_name,
                    "family_name": family_name,
                    "password": final_password
                }

            time.sleep(WAIT_SHORT_SECONDS)

        raise Exception("资料填写超时")

    def wait_for_sso(self, timeout: int = SSO_WAIT_TIMEOUT_SECONDS) -> str:
        """等待 SSO Cookie"""
        self.runtime.log(f"[*] 等待 SSO Cookie (超时: {timeout}s)...")

        deadline = time.time() + timeout

        # 记录已有值
        self._last_sso_values = set()
        try:
            existing_cookies = self.page.cookies(all_info=True, all_domains=True)
            for ck in existing_cookies:
                if ck.get("name", "").strip().lower() == "sso" and ck.get("value"):
                    self._last_sso_values.add(ck.get("value"))
        except Exception:
            pass

        accepted_domains = (".x.ai", "x.ai", ".grok.com", "grok.com")

        while time.time() < deadline:
            all_cookies = self.page.cookies(all_info=True, all_domains=True)
            for ck in all_cookies:
                cookie_name = ck.get("name", "").strip().lower()
                cookie_value = ck.get("value")
                cookie_domain = str(ck.get("domain", "") or "")

                if cookie_name != "sso" or not cookie_value:
                    continue
                if cookie_value in self._last_sso_values:
                    continue
                if cookie_domain and not any(domain in cookie_domain for domain in accepted_domains):
                    continue

                self.runtime.log(f"[*] ✅ 成功捕获 SSO Cookie (来自: {cookie_domain or 'N/A'})")
                return cookie_value

            # 检查是否需要处理 Turnstile
            ts_state = self.page.run_js('''
                const c = document.querySelector('input[name="cf-turnstile-response"]');
                return c ? (c.value ? 'ready' : 'pending') : 'not-found';
            ''')

            if ts_state == "pending":
                try:
                    tk = self._get_turnstile_token()
                    if tk:
                        self.page.run_js("const c = document.querySelector('input[name=\"cf-turnstile-response\"]'); c.value = arguments[0];", tk)
                except Exception:
                    pass

            # 检查访问被拒绝
            body_text = self.page.html.lower()
            if "access denied" in body_text and ("cloudflare" in body_text or "1020" in body_text):
                raise Exception("Access denied (Cloudflare blocked)")

            if "too many requests" in body_text:
                raise Exception("Rate limited (429)")

            time.sleep(COOKIE_POLL_INTERVAL_SECONDS)

        raise Exception("SSO Cookie 获取超时")

    def run(self, email: str, password: Optional[str] = None) -> dict:
        """
        执行完整注册流程

        Args:
            email: 邮箱地址
            password: 可选密码（不提供则自动生成）

        Returns:
            dict: 包含 email, password, sso, sso_rw, given_name, family_name
        """
        if not DRISSION_AVAILABLE:
            raise RuntimeError("DrissionPage 未安装，请执行: pip install DrissionPage")

        # 启动浏览器
        self.start_browser()

        try:
            # 打开注册页
            self.open_signup_page()

            # 提交邮箱
            submit_result = self.submit_email(email)
            if submit_result is False:
                # 检查是否是域名被拒绝（通过域追踪器确认）
                domain = email.split('@')[-1].lower()
                record = self.domain_tracker.get_record(domain)
                if record['is_cooling'] or record['reject_count'] > 0:
                    raise Exception(f"DOMAIN_REJECTED: 邮箱域名 {domain} 被 xAI 拒绝，请更换邮箱")
                raise Exception("邮箱提交失败")

            # 等待验证码
            if not self.otp_callback:
                raise RuntimeError("需要提供 otp_callback 来获取验证码")

            code = self.otp_callback()
            if not code:
                raise RuntimeError("未获取到验证码")

            # 填写验证码
            if not self.fill_verification_code(code):
                raise Exception("验证码填写失败")

            # 填写资料
            profile = self.fill_profile(password)

            # 等待 SSO
            sso = self.wait_for_sso()
            sso_rw = ""

            # 尝试获取 sso-rw
            all_cookies = self.page.cookies(all_info=True, all_domains=True)
            for ck in all_cookies:
                if ck.get("name") == "sso-rw" and ck.get("value"):
                    sso_rw = ck.get("value")
                    break

            return {
                "email": email,
                "password": profile["password"],
                "sso": sso,
                "sso_rw": sso_rw,
                "given_name": profile["given_name"],
                "family_name": profile["family_name"],
            }

        finally:
            self.stop_browser()
