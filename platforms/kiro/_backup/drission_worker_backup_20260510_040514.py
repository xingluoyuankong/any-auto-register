"""
Kiro 浏览器注册 - DrissionPage Worker (优化版)
基于 grok/drission_worker.py 的最佳实践适配到 Kiro 架构

核心特性：
1. Chrome 扩展自动注入 (TurnstilePatch)
2. 智能重试和退避策略
3. AWS Builder ID 多步注册流程可视化
4. Cognito Token 精准捕获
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

# 常量定义
BROWSER_RESTART_DELAY_SECONDS = 0.35
WAIT_SHORT_SECONDS = 0.8
WAIT_MEDIUM_SECONDS = 1.5
WAIT_LONG_SECONDS = 3.0
TURNSTILE_WAIT_SECONDS = 6.0
COOKIE_POLL_INTERVAL_SECONDS = 3.0
EMAIL_PAGE_TIMEOUT_SECONDS = 30
CODE_PAGE_TIMEOUT_SECONDS = 35
AWS_STEP_TIMEOUT_SECONDS = 120
DOMAIN_COOLDOWN_SECONDS = 20 * 60

KIRO_URL = "https://app.kiro.dev"
AWS_SIGNIN_DOMAIN = "signin.aws"
AWS_PROFILE_DOMAIN = "profile.aws.amazon.com"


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
    """邮箱域名质量追踪器"""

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


class DrissionKiroWorker:
    """
    Kiro 注册 Worker - DrissionPage 实现
    适配 any-auto-register 的 BrowserRegistrationAdapter 架构
    """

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
        self._last_token_values: set = set()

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
                platform_name="kiro",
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
            prefix=f"chrome_kiro_",
            dir=str(self.runtime.browser_cache_root)
        )
        options.set_user_data_path(self._chrome_temp_dir)

        # 调试端口
        debug_port = self._allocate_debug_port()
        options.set_local_port(debug_port)

        return options
    
    def _apply_basic_options(self, options) -> None:
        """应用基础浏览器选项 - 采用成功项目的简洁配置"""
        # ✅ 采用成功项目的简洁配置（参考 grok-register-main）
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

    def _is_visible(self, selector: str, timeout: float = 1.0) -> bool:
        """检查元素是否可见"""
        try:
            ele = self.page.ele(selector, timeout=timeout)
            if ele:
                return ele.is_visible()
        except Exception:
            pass
        return False

    def _click_by_text(self, texts: list, timeout: int = 10) -> bool:
        """通过文本点击元素"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                clicked = self.page.run_js("""
                    const texts = arguments[0];
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                        const rect = node.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    }
                    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
                    let node;
                    while (node = walker.nextNode()) {
                        const text = node.textContent.trim();
                        if (texts.includes(text)) {
                            const el = node.parentElement;
                            if (el && isVisible(el)) {
                                el.click();
                                return true;
                            }
                        }
                    }
                    return false;
                """, texts)
                if clicked:
                    return True
            except Exception:
                pass
            time.sleep(0.5)
        return False

    def _check_and_retry_on_aws_error(self, button_selector: str, description: str, max_retries: int = 3) -> bool:
        """检测 AWS 错误弹窗并重试点击按钮（参考 Kiro 成功案例）"""
        self.runtime.log(f"[*] 检测 AWS 错误弹窗...")
        
        # 错误弹窗的多种可能选择器
        error_selectors = [
            'div.awsui_content_mx3cw_97dyn_391',
            '[class*="awsui_content_"]',
            '.awsui-flash-error',
            '[data-testid="flash-error"]'
        ]
        
        error_texts = [
            '抱歉，处理您的请求时出错',
            'Sorry, there was an error processing your request',
            'error processing your request',
            'Please try again',
            '请重试'
        ]
        
        for retry in range(max_retries):
            # 等待一下让页面响应
            time.sleep(1.5)
            
            # 检查是否有错误弹窗
            has_error = False
            for selector in error_selectors:
                try:
                    error_elements = self.page.eles(selector, timeout=1)
                    for el in error_elements:
                        text = el.text
                        if text and any(err_text in text for err_text in error_texts):
                            has_error = True
                            self.runtime.log(f"[⚠] 检测到错误弹窗: \"{text[:50]}...\"")
                            break
                    if has_error:
                        break
                except Exception:
                    continue
            
            if not has_error:
                # 没有错误，操作成功
                self.runtime.log(f"[*] 无错误弹窗，{description}操作成功")
                return True
            
            if retry < max_retries - 1:
                self.runtime.log(f"[*] 重试点击{description} ({retry + 2}/{max_retries})...")
                time.sleep(2)
                
                # 重新点击按钮
                try:
                    btn = self.page.ele(button_selector, timeout=5)
                    if btn and btn.is_visible():
                        btn.click()
                        self.runtime.log(f"[*] 已重新点击{description}")
                except Exception as e:
                    self.runtime.log(f"[!] 重新点击{description}失败: {e}")
        
        self.runtime.log(f"[!] {description}多次重试后仍然失败")
        return False

    def _click_submit_button(self, timeout: int = 8) -> bool:
        """点击提交按钮"""
        texts = ["Continue", "Next", "Verify", "Create account", "Sign in", "Submit", "Continue"]
        
        deadline = time.time() + timeout
        while time.time() < deadline:
            # 1. 尝试通过 ele 定位
            for text in texts:
                try:
                    btn = self.page.ele(f'text:{text}', timeout=1)
                    if btn and btn.is_visible():
                        btn.click()
                        # 关键修复：点击后检测 AWS 错误弹窗
                        button_selector = f'text:{text}'
                        if self._check_and_retry_on_aws_error(button_selector, f"提交按钮({text})"):
                            return True
                        else:
                            continue
                except Exception:
                    pass
            
            # 2. 尝试 button[type=submit]
            try:
                btn = self.page.ele('css:button[type="submit"]', timeout=1)
                if btn and btn.is_visible() and not btn.is_disabled():
                    btn.click()
                    # 关键修复：点击后检测 AWS 错误弹窗
                    if self._check_and_retry_on_aws_error('css:button[type="submit"]', "提交按钮"):
                        return True
                    else:
                        continue
            except Exception:
                pass
            
            # 3. JS fallback
            if self._click_by_text(texts, timeout=1):
                # 关键修复：JS 点击后也检测错误弹窗
                time.sleep(1.5)
                if not self._check_aws_error_exists():
                    return True
                
            time.sleep(0.5)
        return False

    def _check_aws_error_exists(self) -> bool:
        """检查是否存在 AWS 错误弹窗"""
        error_selectors = [
            'div.awsui_content_mx3cw_97dyn_391',
            '[class*="awsui_content_"]',
            '.awsui-flash-error',
            '[data-testid="flash-error"]'
        ]
        
        error_texts = [
            '抱歉，处理您的请求时出错',
            'Sorry, there was an error processing your request',
            'error processing your request',
            'Please try again',
            '请重试'
        ]
        
        for selector in error_selectors:
            try:
                error_elements = self.page.eles(selector, timeout=1)
                for el in error_elements:
                    text = el.text
                    if text and any(err_text in text for err_text in error_texts):
                        return True
            except Exception:
                continue
        return False

    def _fill_input(self, selectors: list, value: str, timeout: int = 20) -> bool:
        """填写输入框 - 参考 grok-register-main 的成功实现"""
        deadline = time.time() + timeout
        
        # 优先尝试 JavaScript 方式（更可靠）
        while time.time() < deadline:
            try:
                filled = self.page.run_js("""
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                        const rect = node.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    }
                    
                    const selectors = arguments[0];
                    const value = arguments[1];
                    
                    for (let i = 0; i < selectors.length; i++) {
                        const sel = selectors[i];
                        let input;
                        
                        if (sel.startsWith('css:')) {
                            input = document.querySelector(sel.slice(4));
                        } else if (sel.startsWith('@name=')) {
                            input = document.querySelector('[name="' + sel.slice(6) + '"]');
                        } else {
                            input = document.querySelector(sel);
                        }
                        
                        if (input && isVisible(input)) {
                            input.focus();
                            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                            if (nativeSetter) {
                                nativeSetter.call(input, value);
                            } else {
                                input.value = value;
                            }
                            input.dispatchEvent(new Event('input', { bubbles: true }));
                            input.dispatchEvent(new Event('change', { bubbles: true }));
                            return 'filled';
                        }
                    }
                    return 'not-found';
                """, selectors, value)
                
                if filled == 'filled':
                    return True
            except Exception as e:
                self.runtime.log(f"[!] JavaScript 填写失败: {e}")
            
            # 回退到 DrissionPage 方式
            for sel in selectors:
                try:
                    ele = self.page.ele(sel, timeout=1)
                    if ele and ele.is_visible():
                        ele.click()
                        ele.clear()
                        ele.input(value)
                        return True
                except Exception:
                    pass
            time.sleep(0.5)
        return False

    def _wait_for_url(self, substring: str, timeout: int = 60) -> bool:
        """等待 URL 包含指定字符串"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if substring in self.page.url:
                return True
            time.sleep(1)
        return False

    def _get_turnstile_token(self) -> Optional[str]:
        """获取 Turnstile 令牌"""
        self.runtime.log("[*] 开始获取 Turnstile token...")
        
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

        # 等待并获取 token
        click_attempts = 0
        max_click_attempts = 3
        
        for i in range(30):
            try:
                # 检测页面是否跳转
                current_url = self.page.url
                if current_url != initial_url:
                    self.runtime.log(f"[*] 页面已跳转: {initial_url} -> {current_url}")
                    res = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                    if res:
                        self.runtime.log(f"[*] 从新页面获取到 Turnstile token")
                        return res
                    self.runtime.log(f"[*] 页面跳转后无Turnstile，可能已验证成功")
                    return "skip"
                
                # 尝试直接获取
                res = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                if res:
                    self.runtime.log(f"[*] 成功获取 Turnstile token (尝试 {i+1} 次)")
                    return res

                if click_attempts >= max_click_attempts:
                    self.runtime.log(f"[*] 已点击 {max_click_attempts} 次，等待页面响应...")
                    time.sleep(2)
                    continue

                # 方法1: 使用 DrissionPage 的 Shadow DOM API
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
                except Exception:
                    pass

                # 方法2: 使用 JavaScript 直接点击 iframe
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
                except Exception:
                    pass

                # 方法3: 查找所有 checkbox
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
                except Exception:
                    pass
                    
            except Exception:
                pass
            
            time.sleep(1)
        
        self.runtime.log("[!] 获取 Turnstile token 超时")
        return None

    def _handle_cf_full_block(self, timeout: int = 120) -> bool:
        """处理 CF 全页拦截"""
        deadline = time.time() + timeout
        warned = False
        
        while time.time() < deadline:
            try:
                body_text = self.page.run_js("return document.body.innerText.toLowerCase()")
                
                full_block_signals = [
                    "just a moment", "checking your browser", "verifying you are human",
                    "verify you are human", "performing security verification",
                    "security check to access", "ray id"
                ]
                
                is_blocked = any(kw in body_text for kw in full_block_signals)
                
                if not is_blocked:
                    return True
                    
                if not warned:
                    self.runtime.log("检测到 Cloudflare 全页拦截，等待验证...")
                    warned = True
                    
                # 尝试点击 Turnstile
                self._get_turnstile_token()
                    
            except Exception:
                pass
                
            time.sleep(2)
            
        return False

    def open_kiro_signin(self, max_retries: int = 3) -> None:
        """直接访问 AWS Builder ID 注册页面 - 采用成功项目的方法"""
        self.runtime.log("[*] 正在直接访问 AWS Builder ID 注册页面...")
        
        for attempt in range(max_retries):
            try:
                # 直接访问 AWS 注册页面，参考成功的 Kiro 项目
                self.page.get("https://view.awsapps.com/start")
                self.runtime.log("[*] 已访问 https://view.awsapps.com/start")
            except Exception as exc:
                self.runtime.log(f"[!] 页面加载失败: {exc}")
                time.sleep(WAIT_MEDIUM_SECONDS)
                continue

            time.sleep(WAIT_MEDIUM_SECONDS)
            
            # 检查页面是否加载完成
            if "view.awsapps.com" in self.page.url or self.page.run_js("return document.readyState") == "complete":
                self.runtime.log("[*] AWS 注册页面已就绪")
                return

            self.restart_browser()
            time.sleep(WAIT_MEDIUM_SECONDS)

        raise Exception(f"AWS 注册页面加载失败，已重试 {max_retries} 次")

    def click_aws_builder_id(self, timeout: int = 30) -> bool:
        """点击 AWS Builder ID 选项 - 排除 Google 按钮，确保点击 AWS"""
        self.runtime.log("[*] 选择 AWS Builder ID 登录方式...")
        
        # 首先等待页面完全加载
        self.runtime.log("[*] 等待页面加载和渲染...")
        time.sleep(1)
        
        # 尝试处理 Turnstile CAPTCHA（如果存在）
        try:
            self._get_turnstile_token()
            self.runtime.log("[*] Turnstile 处理完成")
            time.sleep(1)
        except Exception as e:
            self.runtime.log(f"[*] Turnstile 处理跳过或失败: {e}")
        
        deadline = time.time() + timeout
        attempt = 0
        
        while time.time() < deadline:
            attempt += 1
            self.runtime.log(f"[*] 尝试点击 AWS Builder ID (第 {attempt} 次)...")
            
            # 使用 JavaScript 精确查找 AWS Builder ID，排除 Google
            try:
                result = self.page.run_js("""
                    function isVisible(node) {
                        if (!node) return false;
                        const style = window.getComputedStyle(node);
                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                        const rect = node.getBoundingClientRect();
                        return rect.width > 0 && rect.height > 0;
                    }
                    
                    // 必须包含的关键词
                    const requiredKeywords = ['builder', 'aws'];
                    // 排除的关键词
                    const excludeKeywords = ['google', 'gmail'];
                    
                    const candidates = Array.from(document.querySelectorAll('button, a, div, span, [role="button"]'));
                    const matches = [];
                    
                    for (const node of candidates) {
                        if (!isVisible(node) || node.disabled || node.getAttribute('aria-disabled') === 'true') continue;
                        
                        const text = (node.innerText || node.textContent || '').replace(/\\s+/g, '').toLowerCase();
                        
                        // 必须包含 'builder' 和 'aws' 之一
                        const hasRequired = requiredKeywords.some(k => text.includes(k));
                        // 不能包含排除词
                        const hasExcluded = excludeKeywords.some(k => text.includes(k));
                        
                        if (hasRequired && !hasExcluded) {
                            matches.push({
                                node: node,
                                text: text,
                                priority: text.includes('builder id') ? 3 : (text.includes('aws builder') ? 2 : 1)
                            });
                        }
                    }
                    
                    // 按优先级排序，优先选择包含 'builder id' 的
                    matches.sort((a, b) => b.priority - a.priority);
                    
                    if (matches.length > 0) {
                        const best = matches[0];
                        best.node.click();
                        return {
                            clicked: true,
                            text: best.text,
                            priority: best.priority,
                            totalFound: matches.length
                        };
                    }
                    
                    return { clicked: false, text: '', priority: 0, totalFound: 0 };
                """)
                
                if result['clicked']:
                    self.runtime.log(f"[*] 成功点击 AWS Builder ID: '{result['text']}' (优先级: {result['priority']}, 找到 {result['totalFound']} 个匹配)")
                    time.sleep(2)
                    return True
                else:
                    self.runtime.log(f"[*] 未找到合适的 AWS Builder ID 按钮")
                    
            except Exception as e:
                self.runtime.log(f"[!] JavaScript 点击失败: {e}")
            
            # 如果 JS 点击失败，尝试 DrissionPage 方式作为回退
            try:
                # 优先尝试精确匹配 "Builder ID"
                for text in ["Builder ID", "AWS Builder ID"]:
                    try:
                        ele = self.page.ele(f'text:{text}', timeout=1)
                        if ele and ele.is_visible():
                            # 再次检查文本，确保不是 Google 相关
                            ele_text = (ele.text or "").lower()
                            if "google" not in ele_text and "gmail" not in ele_text:
                                ele.click()
                                self.runtime.log(f"[*] 通过 DrissionPage 点击了 '{text}'")
                                time.sleep(2)
                                return True
                    except Exception:
                        pass
            except Exception as e:
                self.runtime.log(f"[!] DrissionPage 点击失败: {e}")
            
            time.sleep(1)
        
        self.runtime.log("[!] 未能点击 AWS Builder ID 选项")
        return False

    def _handle_aws_profile_spa(self, email: str, password: str) -> None:
        """处理 AWS profile 多步注册 SPA - 增强版"""
        deadline = time.time() + 300
        
        email_selectors = [
            'css:input[placeholder*="username@example.com"]',
            'css:input[type="email"]',
            '@name=email',
            '@name=username',
            'css:input[placeholder*="email"]',
            'css:input[id*="email"]',
        ]
        name_selectors = [
            'css:input[placeholder*="Maria"]',
            'css:input[placeholder*="name" i]',
            '@name=name',
            '@name=fullName',
            'css:input[placeholder*="姓名"]',
            'css:input[placeholder*="Name"]',
        ]
        otp_selectors = [
            'css:input[placeholder*="6"]',
            '@name=otp',
            '@name=code',
            'css:input[autocomplete="one-time-code"]',
            'css:input[inputmode="numeric"]',
            'css:input[maxlength="6"]',
            'css:input[placeholder*="verification"]',
            'css:input[placeholder*="验证码"]',
        ]
        pwd_selectors = [
            'css:input[type="password"]',
            '@name=password',
            'css:input[placeholder*="password"]',
            'css:input[placeholder*="密码"]',
        ]
        
        handled_steps = set()
        enter_email_retries = 0
        prev_hash = None
        hash_stuck_since = None
        
        while time.time() < deadline:
            url = self.page.url
            hash_part = url.split("#")[-1] if "#" in url else ""
            
            # 跳回了 kiro.dev -> 完成
            if "kiro.dev" in url and "profile.aws" not in url and "signin.aws" not in url:
                self.runtime.log("[*] 成功返回 Kiro，注册流程完成")
                return
            
            # 检测 hash 是否卡住（同一 hash 停留过久）
            current_step_key = hash_part.split("/")[-1] if hash_part else ""
            if current_step_key == prev_hash:
                if hash_stuck_since is None:
                    hash_stuck_since = time.time()
                elif time.time() - hash_stuck_since > 20:
                    # 卡住了，允许重试当前步骤
                    if current_step_key in handled_steps:
                        self.runtime.log(f"[*] 步骤 {current_step_key} 卡住超过20秒，允许重试")
                        handled_steps.discard(current_step_key)
                        hash_stuck_since = None
            else:
                prev_hash = current_step_key
                hash_stuck_since = None
            
            # --- enter-email 步 ---
            if "enter-email" in hash_part and "enter-email" not in handled_steps:
                enter_email_retries += 1
                if enter_email_retries > 5:
                    raise RuntimeError(f"AWS enter-email 步骤重试超 5 次")
                
                self.runtime.log(f"[*] AWS 步骤: 确认邮箱 (第{enter_email_retries}次)")
                
                # 参考 Kiro 成功实现，使用更精确的步骤控制
                # 步骤1: 填写邮箱（使用 JavaScript 原生方式）
                self.runtime.log(f"[*] 填写邮箱: {email}")
                email_filled = False
                try:
                    email_filled = self.page.run_js(f"""
                        function isVisible(node) {{
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }}
                        
                        const email = arguments[0];
                        
                        // 查找邮箱输入框（参考 Kiro 成功实现的选择器）
                        const selectors = [
                            'input[placeholder="username@example.com"]',
                            'input[type="email"]',
                            'input[name="email"]',
                            'input[placeholder*="email"]',
                            'input[placeholder*="邮箱"]'
                        ];
                        
                        for (const sel of selectors) {{
                            const input = document.querySelector(sel);
                            if (input && isVisible(input)) {{
                                input.focus();
                                const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                                if (nativeSetter) {{
                                    nativeSetter.call(input, email);
                                }} else {{
                                    input.value = email;
                                }}
                                input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                return 'filled';
                            }}
                        }}
                        
                        return 'not-found';
                    """, email)
                    
                    if email_filled == 'filled':
                        self.runtime.log("[*] 邮箱填写成功 (JavaScript)")
                        email_filled = True
                    else:
                        self.runtime.log("[*] JavaScript 未找到邮箱输入框，尝试 DrissionPage 方式")
                except Exception as e:
                    self.runtime.log(f"[!] JavaScript 邮箱填写失败: {e}")
                
                # 如果 JavaScript 失败，回退到 DrissionPage
                if not email_filled:
                    for sel in email_selectors:
                        try:
                            ele = self.page.ele(sel, timeout=2)
                            if ele and ele.is_visible():
                                cur = ele.attr('value') or ""
                                if not cur:
                                    ele.click()
                                    ele.clear()
                                    ele.input(email)
                                    email_filled = True
                                    break
                        except Exception:
                            pass
                
                if not email_filled:
                    raise RuntimeError("无法填写邮箱输入框")
                
                time.sleep(1)
                
                # 步骤2: 点击第一个继续按钮（参考 Kiro 实现）
                self.runtime.log("[*] 点击第一个继续按钮...")
                continue_clicked = False
                try:
                    continue_clicked = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        
                        // 查找继续按钮（参考 Kiro 成功实现）
                        const selectors = [
                            'button[data-testid="test-primary-button"]',
                            'button[type="submit"]',
                            'button:contains("Continue")',
                            'button:contains("Next")',
                            'button:contains("继续")',
                            'button:contains("下一步")'
                        ];
                        
                        for (const sel of selectors) {
                            let btn;
                            if (sel.includes(':contains(')) {
                                // 处理文本包含选择器
                                const text = sel.match(/:contains\("([^"]+)"\)/)[1];
                                const buttons = document.querySelectorAll('button, input[type="submit"]');
                                for (const button of buttons) {
                                    if (isVisible(button) && !button.disabled) {
                                        const buttonText = (button.innerText || button.textContent || button.value || '').toLowerCase();
                                        if (buttonText.includes(text.toLowerCase())) {
                                            btn = button;
                                            break;
                                        }
                                    }
                                }
                            } else {
                                btn = document.querySelector(sel);
                            }
                            
                            if (btn && isVisible(btn) && !btn.disabled) {
                                btn.click();
                                return 'clicked';
                            }
                        }
                        
                        return 'not-found';
                    """)
                    
                    if continue_clicked == 'clicked':
                        self.runtime.log("[*] 第一个继续按钮点击成功 (JavaScript)")
                        continue_clicked = True
                    else:
                        self.runtime.log("[*] JavaScript 未找到继续按钮，尝试 DrissionPage 方式")
                except Exception as e:
                    self.runtime.log(f"[!] JavaScript 继续按钮点击失败: {e}")
                
                # 如果 JavaScript 失败，回退到 DrissionPage
                if not continue_clicked:
                    if not self._click_submit_button(timeout=5):
                        raise RuntimeError("无法点击继续按钮")
                
                # 关键修复：检测 AWS 错误弹窗并重试
                if continue_clicked:
                    self.runtime.log("[*] 检测第一个继续按钮后的 AWS 错误...")
                    time.sleep(2)  # 等待错误弹窗出现
                    
                    if self._check_aws_error_exists():
                        self.runtime.log("[!] 检测到 AWS 错误弹窗，进行重试...")
                        # 重新点击继续按钮
                        for retry in range(3):
                            self.runtime.log(f"[*] 重试点击继续按钮 ({retry + 1}/3)...")
                            try:
                                retry_clicked = self.page.run_js("""
                                    function isVisible(node) {
                                        if (!node) return false;
                                        const style = window.getComputedStyle(node);
                                        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                        const rect = node.getBoundingClientRect();
                                        return rect.width > 0 && rect.height > 0;
                                    }
                                    
                                    const selectors = [
                                        'button[data-testid="test-primary-button"]',
                                        'button[type="submit"]'
                                    ];
                                    
                                    for (const sel of selectors) {
                                        const btn = document.querySelector(sel);
                                        if (btn && isVisible(btn) && !btn.disabled) {
                                            btn.click();
                                            return 'clicked';
                                        }
                                    }
                                    return 'not-found';
                                """)
                                
                                if retry_clicked == 'clicked':
                                    self.runtime.log("[*] 重试点击成功")
                                    time.sleep(2)
                                    if not self._check_aws_error_exists():
                                        self.runtime.log("[*] 重试后无错误，继续执行")
                                        break
                                else:
                                    self.runtime.log("[!] 重试点击失败")
                            except Exception as e:
                                self.runtime.log(f"[!] 重试点击异常: {e}")
                
                # 关键修复：等待页面跳转或内容变化
                self.runtime.log("[*] 等待页面响应...")
                initial_hash = self.page.url.split("#")[-1] if "#" in self.page.url else ""
                page_changed = False
                
                # 等待最多10秒，检测页面是否跳转
                for wait_i in range(10):
                    time.sleep(1)
                    current_hash = self.page.url.split("#")[-1] if "#" in self.page.url else ""
                    
                    # 检查 hash 是否变化
                    if current_hash != initial_hash:
                        self.runtime.log(f"[*] 页面已跳转: {initial_hash} -> {current_hash}")
                        page_changed = True
                        break
                    
                    # 检查是否出现新的输入框（说明进入下一步）
                    try:
                        has_new_inputs = self.page.run_js("""
                            const nameSelectors = [
                                'input[placeholder="Maria José Silva"]',
                                'input[placeholder*="Name"]',
                                'input[placeholder*="姓名"]',
                                'input[name="name"]'
                            ];
                            
                            for (const sel of nameSelectors) {
                                const input = document.querySelector(sel);
                                if (input && input.offsetParent !== null) {
                                    return true;
                                }
                            }
                            return false;
                        """)
                        
                        if has_new_inputs:
                            self.runtime.log("[*] 检测到新的输入框，页面已进入下一步")
                            page_changed = True
                            break
                    except Exception:
                        pass
                
                if not page_changed:
                    self.runtime.log("[!] 页面可能未正确跳转，但继续执行...")
                
                time.sleep(2)
                
                # 步骤3: 等待并填写姓名（如果出现）
                # 检查是否需要填写姓名（新注册流程）
                need_name = False
                try:
                    need_name = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        
                        const nameSelectors = [
                            'input[placeholder="Maria José Silva"]',
                            'input[placeholder*="Name"]',
                            'input[placeholder*="姓名"]',
                            'input[name="name"]'
                        ];
                        
                        for (const sel of nameSelectors) {
                            const input = document.querySelector(sel);
                            if (input && isVisible(input)) {
                                return true;
                            }
                        }
                        
                        return false;
                    """)
                except Exception:
                    need_name = False
                
                if need_name:
                    self.runtime.log("[*] 检测到姓名输入框，填写姓名...")
                    first = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5)).capitalize()
                    last = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5)).capitalize()
                    name = f"{first} {last}"
                    
                    name_filled = False
                    try:
                        name_filled = self.page.run_js(f"""
                            function isVisible(node) {{
                                if (!node) return false;
                                const style = window.getComputedStyle(node);
                                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                const rect = node.getBoundingClientRect();
                                return rect.width > 0 && rect.height > 0;
                            }}
                            
                            const name = arguments[0];
                            
                            const nameSelectors = [
                                'input[placeholder="Maria José Silva"]',
                                'input[placeholder*="Name"]',
                                'input[placeholder*="姓名"]',
                                'input[name="name"]'
                            ];
                            
                            for (const sel of nameSelectors) {{
                                const input = document.querySelector(sel);
                                if (input && isVisible(input)) {{
                                    input.focus();
                                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                                    if (nativeSetter) {{
                                        nativeSetter.call(input, name);
                                    }} else {{
                                        input.value = name;
                                    }}
                                    input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                    input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                    return 'filled';
                                }}
                            }}
                            
                            return 'not-found';
                        """, name)
                        
                        if name_filled == 'filled':
                            self.runtime.log(f"[*] 姓名填写成功 (JavaScript): {name}")
                            name_filled = True
                    except Exception as e:
                        self.runtime.log(f"[!] JavaScript 姓名填写失败: {e}")
                    
                    # 如果 JavaScript 失败，回退到 DrissionPage
                    if not name_filled:
                        name_deadline = time.time() + 10
                        while time.time() < name_deadline and not name_filled:
                            for sel in name_selectors:
                                try:
                                    ele = self.page.ele(sel, timeout=1)
                                    if ele and ele.is_visible():
                                        ele.click()
                                        ele.clear()
                                        ele.input(name)
                                        if ele.attr('value'):
                                            self.runtime.log(f"[*] 姓名填写成功 (DrissionPage): {name}")
                                            name_filled = True
                                            break
                                except Exception:
                                    pass
                            if not name_filled:
                                time.sleep(0.5)
                    
                    time.sleep(1)
                    
                    # 步骤4: 点击第二个继续按钮（姓名后的按钮）
                    self.runtime.log("[*] 点击第二个继续按钮...")
                    try:
                        second_continue_clicked = self.page.run_js("""
                            function isVisible(node) {
                                if (!node) return false;
                                const style = window.getComputedStyle(node);
                                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                const rect = node.getBoundingClientRect();
                                return rect.width > 0 && rect.height > 0;
                            }
                            
                            // 查找第二个继续按钮（参考 Kiro 实现）
                            const selectors = [
                                'button[data-testid="signup-next-button"]',
                                'button[data-testid="test-primary-button"]',
                                'button[type="submit"]',
                                'button:contains("Continue")',
                                'button:contains("Next")'
                            ];
                            
                            for (const sel of selectors) {
                                let btn;
                                if (sel.includes(':contains(')) {
                                    const text = sel.match(/:contains\("([^"]+)"\)/)[1];
                                    const buttons = document.querySelectorAll('button, input[type="submit"]');
                                    for (const button of buttons) {
                                        if (isVisible(button) && !button.disabled) {
                                            const buttonText = (button.innerText || button.textContent || button.value || '').toLowerCase();
                                            if (buttonText.includes(text.toLowerCase())) {
                                                btn = button;
                                                break;
                                            }
                                        }
                                    }
                                } else {
                                    btn = document.querySelector(sel);
                                }
                                
                                if (btn && isVisible(btn) && !btn.disabled) {
                                    btn.click();
                                    return 'clicked';
                                }
                            }
                            
                            return 'not-found';
                        """)
                        
                        if second_continue_clicked == 'clicked':
                            self.runtime.log("[*] 第二个继续按钮点击成功 (JavaScript)")
                        else:
                            self.runtime.log("[*] JavaScript 未找到第二个继续按钮，尝试 DrissionPage 方式")
                            if not self._click_submit_button(timeout=5):
                                self.runtime.log("[*] 未找到第二个继续按钮，可能不需要")
                    except Exception as e:
                        self.runtime.log(f"[!] 第二个继续按钮点击失败: {e}")
                    
                    # 关键修复：等待页面跳转或内容变化
                    self.runtime.log("[*] 等待第二个按钮页面响应...")
                    initial_hash = self.page.url.split("#")[-1] if "#" in self.page.url else ""
                    page_changed = False
                    
                    # 等待最多15秒，检测页面是否跳转（增加等待时间）
                    for wait_i in range(15):
                        time.sleep(1)
                        current_hash = self.page.url.split("#")[-1] if "#" in self.page.url else ""
                        
                        # 检查 hash 是否变化
                        if current_hash != initial_hash:
                            self.runtime.log(f"[*] 页面已跳转: {initial_hash} -> {current_hash}")
                            page_changed = True
                            break
                        
                        # 检查是否出现验证码输入框（说明进入验证步骤）
                        try:
                            has_otp_inputs = self.page.run_js("""
                                function isVisible(node) {
                                    if (!node) return false;
                                    const style = window.getComputedStyle(node);
                                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                    const rect = node.getBoundingClientRect();
                                    return rect.width > 0 && rect.height > 0;
                                }
                                
                                const otpSelectors = [
                                    'input[placeholder*="6-digit"]',
                                    'input[placeholder*="6 位数"]',
                                    'input[placeholder*="6"]',
                                    'input[placeholder*="验证码"]',
                                    'input[placeholder*="verification"]',
                                    'input[placeholder*="Verification code"]',
                                    'input[autocomplete="one-time-code"]',
                                    'input[inputmode="numeric"]',
                                    'input[maxlength="6"]',
                                    'input[name="verificationCode"]',
                                    'input[name="code"]'
                                ];
                                
                                for (const sel of otpSelectors) {
                                    const input = document.querySelector(sel);
                                    if (input && isVisible(input)) {
                                        console.log('Found OTP input with selector:', sel);
                                        return true;
                                    }
                                }
                                return false;
                            """)
                            
                            if has_otp_inputs:
                                self.runtime.log("[*] 检测到验证码输入框，页面已进入验证步骤")
                                page_changed = True
                                break
                        except Exception as e:
                            self.runtime.log(f"[!] 检测验证码输入框失败: {e}")
                            pass
                        
                        # 每5秒输出一次等待状态
                        if wait_i > 0 and wait_i % 5 == 0:
                            self.runtime.log(f"[*] 等待页面跳转中... ({wait_i}/15秒)")
                    
                    if not page_changed:
                        self.runtime.log("[!] 第二个按钮后页面可能未正确跳转，但继续执行...")
                        # 强制等待更长时间，给 AWS 页面充分响应时间
                        self.runtime.log("[*] 强制等待5秒给页面响应时间...")
                        time.sleep(5)
                
                handled_steps.add("enter-email")
                time.sleep(3)
                continue
            
            # --- enter-name 步 ---
            if "enter-name" in hash_part and "enter-name" not in handled_steps:
                self.runtime.log("[*] AWS 步骤: 填写姓名")
                time.sleep(WAIT_MEDIUM_SECONDS)
                
                first = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5)).capitalize()
                last = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5)).capitalize()
                name = f"{first} {last}"
                
                for sel in name_selectors:
                    try:
                        ele = self.page.ele(sel, timeout=1)
                        if ele and ele.is_visible():
                            ele.click()
                            ele.input(name)
                            self.runtime.log(f"[*] 填写姓名: {name}")
                            break
                    except Exception:
                        pass
                
                self._click_submit_button(timeout=5)
                handled_steps.add("enter-name")
                time.sleep(WAIT_MEDIUM_SECONDS)
                continue
            
            # --- verify-email / verify-otp 步 ---
            if ("verify-email" in hash_part or "verify-otp" in hash_part) and "verify-email" not in handled_steps:
                self.runtime.log("[*] AWS 步骤: 填写验证码")
                
                # 等待 OTP 输入框
                otp_el = None
                otp_deadline = time.time() + 30
                while time.time() < otp_deadline:
                    for sel in otp_selectors:
                        try:
                            ele = self.page.ele(sel, timeout=1)
                            if ele and ele.is_visible():
                                otp_el = ele
                                break
                        except Exception:
                            pass
                    if otp_el:
                        break
                    time.sleep(1)
                
                if not otp_el:
                    raise RuntimeError(f"未出现验证码输入框: {self.page.url}")
                
                if not self.otp_callback:
                    raise RuntimeError("Kiro 注册需要邮箱验证码但未提供 otp_callback")
                
                code = self.otp_callback()
                if not code:
                    raise RuntimeError("未获取到邮箱验证码")
                
                self.runtime.log(f"[*] 填写验证码: {code}")
                otp_el.click()
                for digit in str(code).strip():
                    self.page.run_js(f"document.activeElement.value += '{digit}'")
                    time.sleep(0.1)
                
                time.sleep(WAIT_SHORT_SECONDS)
                self._click_submit_button(timeout=5)
                handled_steps.add("verify-email")
                time.sleep(WAIT_MEDIUM_SECONDS)
                continue
            
            # --- create-password 步 ---
            if "create-password" in hash_part and "create-password" not in handled_steps:
                self.runtime.log("[*] AWS 步骤: 设置密码")
                time.sleep(WAIT_SHORT_SECONDS)
                
                pwd_fields = []
                for sel in pwd_selectors:
                    try:
                        eles = self.page.eles(sel, timeout=1)
                        for e in eles:
                            if e.is_visible():
                                pwd_fields.append(e)
                    except Exception:
                        pass
                
                if pwd_fields:
                    for f in pwd_fields:
                        try:
                            f.click()
                            f.input(password)
                            time.sleep(0.2)
                        except Exception:
                            pass
                    time.sleep(WAIT_SHORT_SECONDS)
                    self._click_submit_button(timeout=5)
                
                handled_steps.add("create-password")
                time.sleep(WAIT_MEDIUM_SECONDS)
                continue
            
            time.sleep(1)
        
        raise RuntimeError(f"AWS Builder ID 注册未在规定时间内完成: {self.page.url}")

    def _get_kiro_tokens(self, timeout: int = 30) -> dict:
        """从 localStorage 和 cookies 提取 Cognito tokens 和 session 信息"""
        deadline = time.time() + timeout
        tokens = {
            "accessToken": "",
            "refreshToken": "",
            "idToken": "",
            "sessionToken": "",
            "csrfToken": "",
            "clientId": "",
            "clientSecret": "",
            "expiresIn": 3600,
        }
        
        while time.time() < deadline:
            try:
                # 从 localStorage 获取 tokens
                result = self.page.run_js("""
                    const out = {};
                    for (const k of Object.keys(localStorage)) {
                        out[k] = localStorage.getItem(k);
                    }
                    return out;
                """)
                
                for k, v in result.items():
                    if not v:
                        continue
                    kl = k.lower()
                    if "accesstoken" in kl and not tokens["accessToken"]:
                        tokens["accessToken"] = v
                    elif "refreshtoken" in kl and not tokens["refreshToken"]:
                        tokens["refreshToken"] = v
                    elif "idtoken" in kl and not tokens["idToken"]:
                        tokens["idToken"] = v
                    elif "sessiontoken" in kl and not tokens["sessionToken"]:
                        tokens["sessionToken"] = v
                    elif "csrftoken" in kl and not tokens["csrfToken"]:
                        tokens["csrfToken"] = v
                
                # 从 cookies 获取更多信息
                cookies_result = self.page.run_js("""
                    return document.cookie;
                """)
                
                if cookies_result:
                    # 解析 cookies 字符串
                    for cookie in cookies_result.split(';'):
                        cookie = cookie.strip()
                        if '=' in cookie:
                            parts = cookie.split('=', 1)
                            if len(parts) == 2:
                                name, value = parts
                                name_lower = name.lower().strip()
                                if name_lower == "sessiontoken" and not tokens["sessionToken"]:
                                    tokens["sessionToken"] = value
                                elif name_lower == "csrftoken" and not tokens["csrfToken"]:
                                    tokens["csrfToken"] = value
                                elif name_lower == "accesstoken" and not tokens["accessToken"]:
                                    tokens["accessToken"] = value
                
                # 如果获取到了 accessToken，说明成功
                if tokens["accessToken"]:
                    self.runtime.log(f"[*] 成功提取 accessToken: {tokens['accessToken'][:30]}...")
                    if tokens["sessionToken"]:
                        self.runtime.log(f"[*] 成功提取 sessionToken: {tokens['sessionToken'][:30]}...")
                    return tokens
                    
            except Exception as e:
                self.runtime.log(f"[!] 提取 token 时出错: {e}")
                pass
            time.sleep(2)
        
        self.runtime.log("[!] 提取 token 超时，返回已获取的部分数据")
        return tokens

    def run(self, email: str, password: str = "") -> dict:
        """
        执行完整注册流程
        
        Args:
            email: 邮箱地址
            password: 可选密码（不提供则自动生成）
            
        Returns:
            dict: 包含 email, password, accessToken, refreshToken, idToken
        """
        if not DRISSION_AVAILABLE:
            raise RuntimeError("DrissionPage 未安装，请执行: pip install DrissionPage")
        
        if not self.otp_callback:
            raise RuntimeError("Kiro 注册需要邮箱验证码但未提供 otp_callback")
        
        if not password:
            password = (
                ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=2))
                + ''.join(random.choices("0123456789", k=3))
                + ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5))
                + '!'
            )
        
        # 启动浏览器
        self.start_browser()
        
        try:
            # 1. 直接访问 AWS 注册页面
            self.open_kiro_signin()
            
            # ✅ 跳过 AWS Builder ID 点击，因为我们已经直接访问了 AWS 页面
            self.runtime.log("[*] 已直接访问 AWS 注册页面，跳过选择步骤")
            time.sleep(2)
            
            # 4. 等待进入 AWS 域名（增加等待时间和检测）
            self.runtime.log("[*] 等待跳转到 AWS 登录页...")
            aws_jump_deadline = time.time() + 90
            jumped_to_aws = False
            last_url = self.page.url
            
            while time.time() < aws_jump_deadline:
                current_url = self.page.url
                
                # 检测 URL 变化
                if current_url != last_url:
                    self.runtime.log(f"[*] URL 已变化: {last_url} -> {current_url}")
                    last_url = current_url
                
                # 检测 AWS 域名
                if AWS_SIGNIN_DOMAIN in current_url or AWS_PROFILE_DOMAIN in current_url:
                    jumped_to_aws = True
                    self.runtime.log(f"[*] 成功跳转到 AWS: {current_url}")
                    break
                
                # 检测可能的弹窗或对话框
                try:
                    has_modal = self.page.run_js("""
                        const modals = document.querySelectorAll('[role="dialog"], .modal, .popup, .overlay');
                        for (const modal of modals) {
                            const style = window.getComputedStyle(modal);
                            if (style.display !== 'none' && style.visibility !== 'hidden') {
                                return true;
                            }
                        }
                        return false;
                    """)
                    if has_modal:
                        self.runtime.log("[*] 检测到弹窗，尝试关闭...")
                        self.page.run_js("""
                            const modals = document.querySelectorAll('[role="dialog"], .modal, .popup, .overlay, .close, [aria-label="Close"]');
                            for (const modal of modals) {
                                if (modal.tagName === 'BUTTON' || modal.getAttribute('role') === 'button') {
                                    modal.click();
                                }
                            }
                        """)
                        time.sleep(2)
                except:
                    pass
                
                # 检测是否需要再次点击确认按钮
                try:
                    needs_confirm = self.page.run_js("""
                        const buttons = Array.from(document.querySelectorAll('button, a, [role="button"]'));
                        for (const btn of buttons) {
                            const text = (btn.innerText || btn.textContent || '').toLowerCase();
                            if ((text.includes('continue') || text.includes('next') || text.includes('sign in') || text.includes('confirm')) && !btn.disabled) {
                                return true;
                            }
                        }
                        return false;
                    """)
                    if needs_confirm:
                        self.runtime.log("[*] 检测到需要确认的按钮，尝试点击...")
                        self.page.run_js("""
                            const buttons = Array.from(document.querySelectorAll('button, a, [role="button"]'));
                            for (const btn of buttons) {
                                const text = (btn.innerText || btn.textContent || '').toLowerCase();
                                if ((text.includes('continue') || text.includes('next') || text.includes('sign in') || text.includes('confirm')) && !btn.disabled) {
                                    btn.click();
                                    return true;
                                }
                            }
                            return false;
                        """)
                        time.sleep(3)
                except:
                    pass
                
                time.sleep(1)
            
            if not jumped_to_aws:
                # 尝试再次处理 Turnstile（可能在点击后出现）
                self.runtime.log("[*] 未检测到跳转，尝试处理可能的 Turnstile...")
                try:
                    self._get_turnstile_token()
                    time.sleep(5)
                except:
                    pass
                
                # 再次检查 URL 并输出页面状态
                current_url = self.page.url
                self.runtime.log(f"[*] 当前 URL: {current_url}")
                
                # 检测页面标题和内容
                try:
                    page_title = self.page.run_js("return document.title")
                    self.runtime.log(f"[*] 页面标题: {page_title}")
                except:
                    pass
                
                if AWS_SIGNIN_DOMAIN not in current_url and AWS_PROFILE_DOMAIN not in current_url:
                    raise RuntimeError(f"未跳转到 AWS 登录页: {current_url}")
            
            time.sleep(WAIT_MEDIUM_SECONDS)
            
            # 5. 如果落在 signin.aws，先填邮箱提交
            if AWS_SIGNIN_DOMAIN in self.page.url:
                self.runtime.log(f"[*] 填写邮箱: {email}")
                
                # 参考 grok 的成功实现，使用更全面的选择器
                email_filled = False
                
                # 优先尝试 JavaScript 方式（参考 grok 实现）
                try:
                    email_filled = self.page.run_js(f"""
                        function isVisible(node) {{
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }}
                        
                        const email = arguments[0];
                        
                        // 尝试多种选择器（参考 grok 的成功模式）
                        const selectors = [
                            'input[placeholder*="username@example.com"]',
                            'input[type="email"]',
                            'input[name="email"]',
                            'input[name="username"]',
                            'input[autocomplete="username"]',
                            'input[aria-label*="email"]',
                            'input[aria-label*="username"]',
                            'input[data-testid*="email"]',
                            'input[id*="email"]',
                            'input[class*="email"]'
                        ];
                        
                        for (const sel of selectors) {{
                            const input = document.querySelector(sel);
                            if (input && isVisible(input)) {{
                                input.focus();
                                const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                                if (nativeSetter) {{
                                    nativeSetter.call(input, email);
                                }} else {{
                                    input.value = email;
                                }}
                                input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                return 'filled';
                            }}
                        }}
                        
                        // 如果还是找不到，尝试查找所有可见的输入框
                        const allInputs = document.querySelectorAll('input');
                        for (const input of allInputs) {{
                            if (isVisible(input) && !input.disabled) {{
                                const placeholder = (input.placeholder || '').toLowerCase();
                                const name = (input.name || '').toLowerCase();
                                const id = (input.id || '').toLowerCase();
                                const className = (input.className || '').toLowerCase();
                                
                                if (placeholder.includes('email') || placeholder.includes('username') || 
                                    name.includes('email') || name.includes('username') ||
                                    id.includes('email') || id.includes('username') ||
                                    input.type === 'email') {{
                                    input.focus();
                                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                                    if (nativeSetter) {{
                                        nativeSetter.call(input, email);
                                    }} else {{
                                        input.value = email;
                                    }}
                                    input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                                    input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                                    return 'filled';
                                }}
                            }}
                        }}
                        
                        return 'not-found';
                    """, email)
                    
                    if email_filled == 'filled':
                        self.runtime.log("[*] 邮箱填写成功 (JavaScript)")
                        email_filled = True
                    else:
                        self.runtime.log("[*] JavaScript 未找到邮箱输入框，尝试 DrissionPage 方式")
                except Exception as e:
                    self.runtime.log(f"[!] JavaScript 邮箱填写失败: {e}")
                
                # 回退到 DrissionPage 方式
                if not email_filled:
                    email_selectors = [
                        'css:input[placeholder*="username@example.com"]',
                        'css:input[type="email"]',
                        'css:input[name="email"]',
                        'css:input[name="username"]',
                        'css:input[autocomplete="username"]',
                        '@name=email',
                        '@name=username',
                    ]
                    if not self._fill_input(email_selectors, email, timeout=15):
                        raise RuntimeError(f"未找到邮箱输入框: {self.page.url}")
                time.sleep(1)
                self.runtime.log("[*] 点击邮箱提交按钮...")
                
                # 参考 grok 成功实现，使用 JavaScript 直接查找并点击提交按钮
                submit_clicked = False
                try:
                    submit_clicked = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        
                        // 查找提交按钮的多种方式（只使用有效的 CSS 选择器）
                        const submitSelectors = [
                            'button[type="submit"]',
                            'input[type="submit"]',
                            'button',
                            'input[type="button"]',
                            '[role="button"]'
                        ];
                        
                        // 首先尝试标准选择器
                        for (const sel of submitSelectors) {
                            const btn = document.querySelector(sel);
                            if (btn && isVisible(btn) && !btn.disabled) {
                                btn.click();
                                return 'clicked';
                            }
                        }
                        
                        // 如果找不到，尝试通过文本查找
                        const allButtons = document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"]');
                        for (const btn of allButtons) {
                            if (!isVisible(btn) || btn.disabled) continue;
                            
                            const text = (btn.innerText || btn.textContent || btn.value || '').toLowerCase();
                            if (text.includes('continue') || text.includes('next') || 
                                text.includes('sign in') || text.includes('verify') ||
                                text.includes('submit') || text.includes('登录') ||
                                text.includes('继续') || text.includes('下一步')) {
                                btn.click();
                                return 'clicked';
                            }
                        }
                        
                        // 最后尝试查找表单内的第一个按钮
                        const forms = document.querySelectorAll('form');
                        for (const form of forms) {
                            const firstBtn = form.querySelector('button, input[type="submit"], input[type="button"]');
                            if (firstBtn && isVisible(firstBtn) && !firstBtn.disabled) {
                                firstBtn.click();
                                return 'clicked';
                            }
                        }
                        
                        return 'not-found';
                    """)
                    
                    if submit_clicked == 'clicked':
                        self.runtime.log("[*] 提交按钮点击成功 (JavaScript)")
                        submit_clicked = True
                    else:
                        self.runtime.log("[*] JavaScript 未找到提交按钮，尝试 DrissionPage 方式")
                except Exception as e:
                    self.runtime.log(f"[!] JavaScript 提交按钮点击失败: {e}")
                
                # 回退到 DrissionPage 方式
                if not submit_clicked:
                    if not self._click_submit_button(timeout=5):
                        self.runtime.log("[!] DrissionPage 也未找到提交按钮，尝试按回车键")
                        # 最后尝试按回车键
                        try:
                            self.page.run_js("document.activeElement && document.activeElement.form && document.activeElement.form.submit()")
                            time.sleep(1)
                        except:
                            pass
                
                time.sleep(3)
            
            # 6. 等待进入 profile.aws.amazon.com
            self.runtime.log("[*] 等待进入 AWS 注册流程...")
            deadline_profile = time.time() + 60
            while time.time() < deadline_profile:
                if AWS_PROFILE_DOMAIN in self.page.url:
                    break
                if "kiro.dev" in self.page.url:
                    break
                time.sleep(1)
            
            if AWS_PROFILE_DOMAIN in self.page.url:
                self.runtime.log("[*] 进入 AWS Builder ID 注册流程...")
                self._handle_aws_profile_spa(email, password)
            elif "kiro.dev" in self.page.url:
                self.runtime.log("[*] 已有账号，直接登录成功")
            elif AWS_SIGNIN_DOMAIN in self.page.url:
                # 还在 signin.aws：可能是已有账号密码步骤
                self.runtime.log("[*] 检测到密码输入页，填写密码...")
                
                # 使用 JavaScript 直接填写密码（参考 grok 成功实现）
                password_filled = False
                try:
                    password_filled = self.page.run_js(f"""
                        function isVisible(node) {{
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }}
                        
                        const password = arguments[0];
                        
                        // 查找密码输入框
                        const pwdInput = document.querySelector('input[type="password"]');
                        if (pwdInput && isVisible(pwdInput)) {{
                            pwdInput.focus();
                            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                            if (nativeSetter) {{
                                nativeSetter.call(pwdInput, password);
                            }} else {{
                                pwdInput.value = password;
                            }}
                            pwdInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                            pwdInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                            return 'filled';
                        }}
                        
                        return 'not-found';
                    """, password)
                    
                    if password_filled == 'filled':
                        self.runtime.log("[*] 密码填写成功 (JavaScript)")
                        password_filled = True
                    else:
                        self.runtime.log("[*] JavaScript 未找到密码输入框，尝试 DrissionPage 方式")
                except Exception as e:
                    self.runtime.log(f"[!] JavaScript 密码填写失败: {e}")
                
                # 回退到 DrissionPage 方式
                if not password_filled:
                    pwd_selectors = ['css:input[type="password"]', '@name=password']
                    if not self._fill_input(pwd_selectors, password, timeout=10):
                        self.runtime.log("[!] 未找到密码输入框，可能不需要密码")
                
                # 确保点击继续按钮
                time.sleep(1)
                self.runtime.log("[*] 点击继续按钮...")
                continue_clicked = self._click_submit_button(timeout=5)
                if not continue_clicked:
                    # 尝试通过文本点击继续按钮
                    self._click_by_text(["Continue", "Sign in", "Next"], timeout=3)
                
                time.sleep(3)
                
                # 密码提交后再等一次
                deadline2 = time.time() + 60
                while time.time() < deadline2:
                    if AWS_PROFILE_DOMAIN in self.page.url:
                        self.runtime.log("[*] 密码后跳转到 AWS 注册流程...")
                        self._handle_aws_profile_spa(email, password)
                        break
                    if "kiro.dev" in self.page.url:
                        break
                    time.sleep(1)
            
            # 7. 等待跳回 kiro.dev
            self.runtime.log("[*] 等待跳回 Kiro...")
            if not self._wait_for_url("kiro.dev", timeout=30):
                raise RuntimeError(f"Kiro 注册未跳转回应用: {self.page.url}")
            
            time.sleep(WAIT_LONG_SECONDS)
            
            # 8. 提取 Cognito tokens
            self.runtime.log("[*] 提取 Kiro 访问令牌...")
            tokens = self._get_kiro_tokens(timeout=20)
            
            self.runtime.log(f"[*] 注册成功: {email}")
            # 确保返回完整的数据结构，与 plugin.py 中的 _map_kiro_result 兼容
            result = {
                "email": email,
                "password": password,
                "name": "Kiro User",
                "accessToken": tokens.get("accessToken", ""),
                "refreshToken": tokens.get("refreshToken", ""),
                "idToken": tokens.get("idToken", ""),
                "sessionToken": tokens.get("sessionToken", ""),
                "csrfToken": tokens.get("csrfToken", ""),
                "clientId": tokens.get("clientId", ""),
                "clientSecret": tokens.get("clientSecret", ""),
                "expiresIn": tokens.get("expiresIn", 3600),
            }
            
            # 记录结果摘要
            self.runtime.log("[*] 注册结果摘要:")
            self.runtime.log(f"    - email: {email}")
            self.runtime.log(f"    - accessToken: {'✓ 已获取' if result['accessToken'] else '✗ 未获取'}")
            self.runtime.log(f"    - refreshToken: {'✓ 已获取' if result['refreshToken'] else '✗ 未获取'}")
            self.runtime.log(f"    - sessionToken: {'✓ 已获取' if result['sessionToken'] else '✗ 未获取'}")
            self.runtime.log(f"    - idToken: {'✓ 已获取' if result['idToken'] else '✗ 未获取'}")
            
            return result
            
        except Exception as e:
            self.runtime.log(f"[!] 注册流程异常: {e}")
            # 记录当前页面状态以便调试
            try:
                current_url = self.page.url if self.page else "N/A"
                self.runtime.log(f"[!] 异常时页面 URL: {current_url}")
            except:
                pass
            # 重新抛出异常
            raise
        finally:
            self.stop_browser()


# 兼容性别名
KiroDrissionRegister = DrissionKiroWorker
