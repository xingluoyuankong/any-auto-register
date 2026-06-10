"""
Cursor 浏览器注册 - DrissionPage Worker (基于 Grok 成功案例重写)
参考 E:\API管理工具\grok-register-main\DrissionPage_example.py

核心特性：
1. 简化浏览器启动 - 不使用 with 语句
2. Turnstile 处理 - 使用 page.run_js()
3. 页面交互 - 更多 JavaScript 操作
4. 完善的错误处理和重试机制
"""
from __future__ import annotations

import json
import logging
import os
import random
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

# DrissionPage 导入
try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSION_AVAILABLE = True
except ImportError as e:
    DRISSION_AVAILABLE = False
    logging.getLogger(__name__).warning(f"DrissionPage 导入失败: {e}")

# 常量定义 (参考 Grok)
BROWSER_RESTART_DELAY_SECONDS = 0.35
WAIT_SHORT_SECONDS = 0.8
WAIT_MEDIUM_SECONDS = 1.5
WAIT_LONG_SECONDS = 3.0
TURNSTILE_WAIT_SECONDS = 6.0
COOKIE_POLL_INTERVAL_SECONDS = 3.0
EMAIL_PAGE_TIMEOUT_SECONDS = 30
CODE_PAGE_TIMEOUT_SECONDS = 35

AUTH_URL = "https://authenticator.cursor.sh"
CURSOR_URL = "https://cursor.com"
TURNSTILE_SITEKEY = "0x4AAAAAAAMNIvC45A4Wjjln"


@dataclass
class DrissionRuntimeContext:
    """运行时上下文"""
    instance_id: str
    root_dir: Path
    logs_dir: Path = field(init=False)
    cache_dir: Path = field(init=False)
    browser_cache_root: Path = field(init=False)
    log_fn: Callable[[str], None] = print

    def __post_init__(self) -> None:
        self.root_dir = Path(self.root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir = self.root_dir / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.cache_dir = self.root_dir / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.browser_cache_root = self.cache_dir / "browser"
        self.browser_cache_root.mkdir(parents=True, exist_ok=True)

    def log(self, message: str) -> None:
        self.log_fn(message)


def get_extension_path() -> str:
    """获取 TurnstilePatch 扩展路径"""
    ext_dir = Path(__file__).parent / "turnstile_patch"
    ext_dir.mkdir(parents=True, exist_ok=True)
    
    script_path = ext_dir / "script.js"
    script_content = """
// Turnstile Patcher
try {
    (function() {
        'use strict';
        let screenX = Math.floor(Math.random() * (1200 - 800 + 1)) + 800;
        let screenY = Math.floor(Math.random() * (600 - 400 + 1)) + 400;
        Object.defineProperty(MouseEvent.prototype, 'screenX', {get: () => screenX, configurable: true});
        Object.defineProperty(MouseEvent.prototype, 'screenY', {get: () => screenY, configurable: true});
        Object.defineProperty(PointerEvent.prototype, 'screenX', {get: () => screenX, configurable: true});
        Object.defineProperty(PointerEvent.prototype, 'screenY', {get: () => screenY, configurable: true});
        console.log('[TurnstilePatch] patched');
    })();
} catch(e) { console.error('[TurnstilePatch]', e); }
"""
    if not script_path.exists():
        script_path.write_text(script_content, encoding='utf-8')
    
    manifest_path = ext_dir / "manifest.json"
    manifest_content = {
        "manifest_version": 3,
        "name": "Turnstile Patcher",
        "version": "2.1",
        "content_scripts": [{
            "js": ["./script.js"],
            "matches": ["<all_urls>"],
            "run_at": "document_start",
            "all_frames": True,
            "world": "MAIN"
        }]
    }
    if not manifest_path.exists():
        manifest_path.write_text(json.dumps(manifest_content, indent=2), encoding='utf-8')
    
    return str(ext_dir.absolute())


def detect_browser_path() -> str:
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
                return candidate
    elif platform.system() == "Linux":
        import glob
        pw_chromes = glob.glob(os.path.expanduser("~/.cache/ms-playwright/chromium-*/chrome-linux*/chrome"))
        if pw_chromes:
            return pw_chromes[0]
        for candidate in ["/usr/bin/chromium-browser", "/usr/bin/chromium", "/usr/bin/google-chrome"]:
            if os.path.isfile(candidate):
                return candidate
    return ""


def allocate_debug_port() -> int:
    """分配调试端口"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return sock.getsockname()[1]


def force_kill_browser_pid(pid: int | None) -> bool:
    """强制终止浏览器进程"""
    if not pid or pid <= 0:
        return False
    try:
        if os.name == "nt":
            result = subprocess.run(
                ["taskkill", "/PID", str(pid), "/T", "/F"],
                capture_output=True, text=True, encoding="utf-8",
                errors="ignore", check=False
            )
            return result.returncode == 0
        os.kill(pid, 9)
        return True
    except Exception:
        return False


class DrissionCursorWorker:
    """
    Cursor 注册 Worker - DrissionPage 实现 (基于 Grok 模式)
    """

    def __init__(
        self,
        runtime: DrissionRuntimeContext,
        proxy: Optional[str] = None,
        headless: bool = True,
        otp_callback: Optional[Callable[[], str]] = None,
        phone_callback: Optional[Callable[[], str]] = None,
        captcha_solver: Optional[Any] = None,
    ):
        self.runtime = runtime
        self.proxy = proxy
        self.headless = headless
        self.otp_callback = otp_callback
        self.phone_callback = phone_callback
        self.captcha_solver = captcha_solver

        # 浏览器实例 (参考 Grok: 使用全局变量风格)
        self.browser: Optional[Any] = None
        self.page: Optional[Any] = None
        self._chrome_temp_dir: str = ""
        self._browser_pid: Optional[int] = None

    def _safe_json_dumps(self, data: Any) -> str:
        try:
            return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        except Exception as e:
            return f"<json_encode_failed: {e}>"

    def _element_is_visible(self, element: Any) -> bool:
        if not element:
            return False
        for attr in ("is_visible", "is_displayed"):
            try:
                fn = getattr(element, attr, None)
                if callable(fn):
                    return bool(fn())
            except Exception:
                pass
        try:
            states = getattr(element, "states", None)
            if states is not None:
                for name in ("is_displayed", "displayed", "is_alive"):
                    value = getattr(states, name, None)
                    if callable(value):
                        value = value()
                    if isinstance(value, bool):
                        if name == "is_alive":
                            return value
                        return value
        except Exception:
            pass
        try:
            rect = element.rect
            if rect:
                size = getattr(rect, "size", None)
                if isinstance(size, dict):
                    return size.get("width", 0) > 0 and size.get("height", 0) > 0
        except Exception:
            pass
        return True

    def _element_is_enabled(self, element: Any) -> bool:
        if not element:
            return False
        for attr in ("is_enabled", "is_clickable"):
            try:
                fn = getattr(element, attr, None)
                if callable(fn):
                    return bool(fn())
            except Exception:
                pass
        try:
            states = getattr(element, "states", None)
            if states is not None:
                for name in ("is_enabled", "enabled"):
                    value = getattr(states, name, None)
                    if callable(value):
                        value = value()
                    if isinstance(value, bool):
                        return value
        except Exception:
            pass
        return True

    def _wait_for_email_verification_page(self, timeout: int = 20) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                url = self.page.url or ""
                if "email-verification" in url:
                    self.runtime.log(f"[*] 已进入邮箱验证码页: {url}")
                    return True
                body_text = self.page.run_js("return (document.body && document.body.innerText ? document.body.innerText : '').toLowerCase()") or ""
                if "验证您的邮箱" in body_text or "verify your email" in body_text or "one-time code" in body_text:
                    self.runtime.log(f"[*] 检测到邮箱验证码页文案，当前 URL: {url}")
                    return True
            except Exception:
                pass
            time.sleep(1)
        return False

    def _click_resend_email_code(self) -> bool:
        if not self.page:
            return False
        selectors = [
            'css:button[type="submit"]',
            'css:button',
            'css:[role="button"]',
        ]
        for sel in selectors:
            try:
                buttons = self.page.eles(sel, timeout=1) or []
            except Exception:
                buttons = []
            for btn in buttons:
                try:
                    if not self._element_is_visible(btn) or not self._element_is_enabled(btn):
                        continue
                    text = ((getattr(btn, 'text', None) or '') if not callable(getattr(btn, 'text', None)) else btn.text()).strip()
                    if any(token in text for token in ["立即重发", "重新发送", "重发", "Resend", "resend"]):
                        btn.click()
                        self.runtime.log(f"[*] 已点击重发验证码按钮: {text}")
                        return True
                except Exception:
                    pass
        try:
            clicked = self.page.run_js("""
                const btn = Array.from(document.querySelectorAll('button,[role="button"]')).find(el => {
                    const text = (el.innerText || el.textContent || '').trim();
                    return /立即重发|重新发送|重发|resend/i.test(text) && !el.disabled;
                });
                if (btn) { btn.click(); return text = (btn.innerText || btn.textContent || '').trim(); }
                return '';
            """)
            if clicked:
                self.runtime.log(f"[*] 已通过 JS 点击重发验证码按钮: {clicked}")
                return True
        except Exception as e:
            self.runtime.log(f"[Debug] JS 点击重发验证码失败: {e}")
        return False

    def _write_debug_snapshot(self, name: str, content: str) -> Optional[str]:
        try:
            ts = time.strftime("%Y%m%d_%H%M%S")
            path = self.runtime.logs_dir / f"{self.runtime.instance_id}_{ts}_{name}"
            path.write_text(content, encoding="utf-8", errors="replace")
            self.runtime.log(f"[Debug] 已写入诊断快照: {path}")
            return str(path)
        except Exception as e:
            self.runtime.log(f"[Debug] 写入诊断快照失败({name}): {e}")
            return None

    def _probe_otp_page(self, stage: str) -> None:
        if not self.page:
            self.runtime.log(f"[Debug][{stage}] page 不存在，无法探测 OTP 页面")
            return
        try:
            probe = self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                function pick(obj, keys) {
                    const out = {};
                    for (const k of keys) out[k] = obj && obj[k] !== undefined ? obj[k] : '';
                    return out;
                }
                const inputs = Array.from(document.querySelectorAll('input')).slice(0, 20).map((el, idx) => ({
                    idx,
                    type: el.type || '',
                    name: el.name || '',
                    id: el.id || '',
                    placeholder: el.placeholder || '',
                    autocomplete: el.autocomplete || '',
                    inputMode: el.inputMode || '',
                    maxLength: el.maxLength || 0,
                    visible: isVisible(el),
                    disabled: !!el.disabled,
                    readOnly: !!el.readOnly,
                    valueLen: (el.value || '').length,
                    ariaLabel: el.getAttribute('aria-label') || '',
                    dataOtpTarget: el.getAttribute('data-qclaw-otp-target') || '',
                    rect: pick(el.getBoundingClientRect(), ['x','y','width','height'])
                }));
                const buttons = Array.from(document.querySelectorAll('button')).slice(0, 20).map((el, idx) => ({
                    idx,
                    text: (el.innerText || '').trim().slice(0, 80),
                    type: el.type || '',
                    disabled: !!el.disabled,
                    visible: isVisible(el),
                    ariaLabel: el.getAttribute('aria-label') || ''
                }));
                const iframes = Array.from(document.querySelectorAll('iframe')).slice(0, 10).map((el, idx) => ({
                    idx,
                    src: el.src || '',
                    title: el.title || '',
                    visible: isVisible(el)
                }));
                const bodyText = (document.body && document.body.innerText ? document.body.innerText : '').trim();
                return {
                    url: location.href,
                    title: document.title,
                    readyState: document.readyState,
                    activeTag: document.activeElement ? document.activeElement.tagName : '',
                    activeType: document.activeElement ? (document.activeElement.type || '') : '',
                    activeName: document.activeElement ? (document.activeElement.name || '') : '',
                    inputCount: document.querySelectorAll('input').length,
                    buttonCount: document.querySelectorAll('button').length,
                    iframeCount: document.querySelectorAll('iframe').length,
                    inputs,
                    buttons,
                    iframes,
                    bodyTextHead: bodyText.slice(0, 400)
                };
            """)
            self.runtime.log(f"[Debug][{stage}] OTP 页面探测: {self._safe_json_dumps(probe)}")
        except Exception as e:
            self.runtime.log(f"[Debug][{stage}] OTP 页面探测失败: {e}")

    def _log_post_otp_state(self, stage: str) -> None:
        if not self.page:
            return
        try:
            state = self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                const errorSelectors = [
                    '[role="alert"]',
                    '[aria-live="assertive"]',
                    '[data-testid*="error"]',
                    '.error',
                    '.alert',
                    '.text-red-500',
                    '.text-destructive'
                ];
                const errors = [];
                for (const sel of errorSelectors) {
                    for (const el of document.querySelectorAll(sel)) {
                        if (!isVisible(el)) continue;
                        const text = (el.innerText || '').trim();
                        if (text) errors.push({ selector: sel, text: text.slice(0, 200) });
                    }
                }
                const buttons = Array.from(document.querySelectorAll('button')).slice(0, 20).map((el) => ({
                    text: (el.innerText || '').trim().slice(0, 80),
                    disabled: !!el.disabled,
                    visible: isVisible(el)
                }));
                return {
                    url: location.href,
                    title: document.title,
                    errors,
                    buttons,
                    bodyTextHead: (document.body && document.body.innerText ? document.body.innerText.trim().slice(0, 400) : '')
                };
            """)
            self.runtime.log(f"[Debug][{stage}] OTP 提交后状态: {self._safe_json_dumps(state)}")
        except Exception as e:
            self.runtime.log(f"[Debug][{stage}] OTP 提交后状态探测失败: {e}")

    def create_browser_options(self) -> ChromiumOptions:
        """创建浏览器选项"""
        options = ChromiumOptions()
        options.set_argument("--no-sandbox")
        options.set_argument("--disable-gpu")
        options.set_argument("--disable-dev-shm-usage")
        options.set_argument("--disable-software-rasterizer")
        options.set_argument("--disable-background-networking")
        options.set_argument("--disable-default-apps")
        options.set_argument("--disable-renderer-backgrounding")
        options.set_argument("--disable-popup-blocking")
        options.set_timeouts(base=1)
        
        # 加载 TurnstilePatch 扩展
        ext_path = get_extension_path()
        options.add_extension(ext_path)
        self.runtime.log(f"[*] 已加载 TurnstilePatch 扩展: {ext_path}")
        
        # 代理
        if self.proxy:
            options.set_proxy(self.proxy)
        
        # 浏览器路径
        browser_path = detect_browser_path()
        if browser_path:
            options.set_browser_path(browser_path)
            self.runtime.log(f"[*] 检测到浏览器: {browser_path}")
        
        return options

    def start_browser(self):
        """启动浏览器 (参考 Grok: 不使用 with 语句)"""
        self.runtime.log("[*] 正在启动浏览器...")
        
        # 创建临时目录
        temp_root = self.runtime.browser_cache_root
        temp_root.mkdir(parents=True, exist_ok=True)
        self._chrome_temp_dir = tempfile.mkdtemp(prefix=f"chrome_{self.runtime.instance_id}_", dir=str(temp_root))
        
        # 创建浏览器选项
        options = self.create_browser_options()
        options.set_user_data_path(self._chrome_temp_dir)
        
        # 调试端口
        debug_port = allocate_debug_port()
        options.set_local_port(debug_port)
        
        # 启动浏览器
        self.browser = Chromium(options)
        self._browser_pid = getattr(self.browser, "process_id", None)
        
        # 获取页面
        tabs = self.browser.get_tabs()
        self.page = tabs[-1] if tabs else self.browser.new_tab()
        
        self.runtime.log(f"[*] 浏览器启动成功 (PID: {self._browser_pid})")
        return self.browser, self.page

    def stop_browser(self):
        """停止浏览器"""
        self.runtime.log("[*] 正在停止浏览器...")
        
        killed = False
        if self.browser is not None:
            try:
                self.browser.quit()
                killed = True
            except Exception:
                pass
        
        if not killed and self._browser_pid:
            force_kill_browser_pid(self._browser_pid)
        
        self.browser = None
        self.page = None
        self._browser_pid = None
        
        # 清理临时目录
        if self._chrome_temp_dir and os.path.isdir(self._chrome_temp_dir):
            try:
                shutil.rmtree(self._chrome_temp_dir, ignore_errors=False)
            except Exception:
                time.sleep(0.1)
                shutil.rmtree(self._chrome_temp_dir, ignore_errors=True)
        self._chrome_temp_dir = ""
        
        self.runtime.log("[*] 浏览器已停止")

    def restart_browser(self, reason: str = "manual"):
        """重启浏览器"""
        self.runtime.log(f"[*] 重启浏览器: {reason}")
        self.stop_browser()
        time.sleep(BROWSER_RESTART_DELAY_SECONDS + random.uniform(0.05, 0.25))
        self.start_browser()

    def get_turnstile_token(self) -> Optional[str]:
        """获取 Turnstile 令牌 - 通用方法，不依赖特定结构"""
        self.runtime.log("[*] 开始获取 Turnstile token...")
        
        # 记录初始URL，检测页面跳转
        initial_url = self.page.url
        
        # 首先等待 turnstile 对象可用
        # 旧逻辑最长等待约 15s，太慢；缩短到约 6s，失败时尽快进入下一轮策略。
        for i in range(12):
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
            self.page.run_js("try { turnstile.reset() } catch(e) { }\n")
        except Exception:
            pass

        # 等待并获取 token - 最多点击2次
        click_attempts = 0
        max_click_attempts = 2
        
        for i in range(8):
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

                # 限制点击次数
                if click_attempts >= max_click_attempts:
                    self.runtime.log(f"[*] 已点击 {max_click_attempts} 次，等待页面响应...")
                    time.sleep(2)
                    # 达到点击上限，返回 None 让外层处理
                    return None

                # === 通用方法: 查找并点击所有可能的 Turnstile 元素 ===
                self.runtime.log(f"[*] 尝试通用方法点击 Turnstile (第{click_attempts+1}次)...")
                try:
                    clicked = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        
                        // 方法1: 查找所有 iframe 并点击
                        const iframes = document.querySelectorAll('iframe');
                        for (const iframe of iframes) {
                            const rect = iframe.getBoundingClientRect();
                            if (rect.width > 0 && rect.height > 0) {
                                // 点击 iframe 中心
                                const x = rect.left + rect.width / 2;
                                const y = rect.top + rect.height / 2;
                                const target = document.elementFromPoint(x, y);
                                if (target) {
                                    target.click();
                                    return { clicked: true, method: 'iframe-center' };
                                }
                            }
                        }
                        
                        // 方法2: 查找所有 checkbox
                        const checkboxes = document.querySelectorAll('input[type="checkbox"], input[role="checkbox"], [role="checkbox"]');
                        for (const cb of checkboxes) {
                            if (isVisible(cb) && !cb.checked) {
                                cb.click();
                                return { clicked: true, method: 'checkbox' };
                            }
                        }
                        
                        // 方法3: 查找 Turnstile 容器
                        const containers = document.querySelectorAll('[data-turnstile-sitekey], .cf-turnstile, [class*="turnstile"], [id*="turnstile"]');
                        for (const container of containers) {
                            const rect = container.getBoundingClientRect();
                            if (rect.width > 0 && rect.height > 0) {
                                // 点击容器左侧（checkbox 位置）
                                const x = rect.left + 30;
                                const y = rect.top + rect.height / 2;
                                const target = document.elementFromPoint(x, y);
                                if (target) {
                                    target.click();
                                    return { clicked: true, method: 'container' };
                                }
                            }
                        }
                        
                        // 方法4: 查找所有 div/span 等可点击元素
                        const clickable = document.querySelectorAll('div, span, button');
                        for (const el of clickable) {
                            if (isVisible(el)) {
                                const text = (el.innerText || el.textContent || '').toLowerCase();
                                if (text.includes('verify') || text.includes('check') || text.includes('robot') || text.includes('human')) {
                                    el.click();
                                    return { clicked: true, method: 'text-match' };
                                }
                            }
                        }
                        
                        return { clicked: false, method: 'none' };
                    """)
                    
                    if clicked and clicked.get('clicked'):
                        click_attempts += 1
                        method = clicked.get('method', 'unknown')
                        self.runtime.log(f"[*] ✅ 已点击 Turnstile (方法: {method}, 第{click_attempts}次)")
                        time.sleep(2)
                        
                        # 检查页面是否已跳转
                        try:
                            has_next = self.page.run_js("""
                                return !!(document.querySelector('input[name="otp"], input[name="code"]') || 
                                          document.querySelector('input[type="password"]') ||
                                          document.querySelector('input[autocomplete="one-time-code"]') ||
                                          document.body.innerText.includes('创建密码') ||
                                          document.body.innerText.includes('设置密码') ||
                                          document.body.innerText.includes('magic code'));
                            """)
                            if has_next:
                                self.runtime.log("[*] 🎉 Turnstile 验证通过！")
                                return "skip"
                        except Exception:
                            pass
                    else:
                        self.runtime.log(f"[*] 未找到可点击的 Turnstile 元素")
                        
                except Exception as e:
                    self.runtime.log(f"[Debug] 通用方法失败: {e}")
                    
            except Exception as e:
                self.runtime.log(f"[Debug] 获取 token 失败: {e}")
                pass
            
            time.sleep(1)
        
        self.runtime.log("[!] 获取 Turnstile token 超时")
        return None

    def inject_turnstile(self, token: str) -> bool:
        """注入 Turnstile token"""
        safe = token.replace("\\", "\\\\").replace("'", "\\'")
        script = f"""(function() {{
            const token = '{safe}';
            if (window.turnstile) {{
                const orig = window.turnstile;
                window.turnstile = new Proxy(orig, {{
                    get(target, prop) {{
                        if (prop === 'getResponse') return () => token;
                        if (prop === 'isExpired') return () => false;
                        return Reflect.get(target, prop);
                    }}
                }});
            }}
            const fns = [window._turnstileTokenCallback, window.turnstileCallback, window.onTurnstileSuccess];
            fns.forEach(fn => {{ if (typeof fn === 'function') {{ try {{ fn(token); }} catch(e) {{}} }} }});
            const names = ['captcha', 'cf-turnstile-response'];
            const form = document.querySelector('form') || document.body;
            names.forEach(name => {{
                let f = document.querySelector('input[name="' + name + '"], textarea[name="' + name + '"]');
                if (!f) {{ f = document.createElement('input'); f.type = 'hidden'; f.name = name; form.appendChild(f); }}
                f.value = token;
                f.dispatchEvent(new Event('input', {{bubbles: true}}));
                f.dispatchEvent(new Event('change', {{bubbles: true}}));
            }});
            return true;
        }})();"""
        try:
            return bool(self.page.run_js(script))
        except Exception:
            return False

    def wait_for_token(self, timeout: int = 60) -> str:
        """等待获取 Session Token"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            # Cookie
            try:
                cookies = self.page.cookies(all_info=True)
                for cookie in cookies:
                    if cookie.get("name") == "WorkosCursorSessionToken":
                        val = cookie.get("value", "")
                        if val:
                            self.runtime.log(f"[*] 从 cookie 获取 token: {val[:30]}...")
                            return val
            except Exception:
                pass
            
            # URL
            try:
                url = self.page.url
                if "token=" in url or "session_token=" in url:
                    from urllib.parse import urlparse, parse_qs
                    parsed = urlparse(url)
                    params = parse_qs(parsed.query)
                    for key in ["token", "session_token"]:
                        if key in params:
                            return params[key][0]
            except Exception:
                pass
            
            # Storage
            try:
                tok = self.page.run_js("""() => {
                    return localStorage.getItem('WorkosCursorSessionToken') || 
                           localStorage.getItem('workosSessionToken') || '';
                }""")
                if tok:
                    self.runtime.log(f"[*] 从 storage 获取 token: {tok[:30]}...")
                    return tok
            except Exception:
                pass
            
            time.sleep(COOKIE_POLL_INTERVAL_SECONDS)
        
        return ""

    def run(self, email: str, password: str = "") -> dict:
        """运行 Cursor 注册流程"""
        if not self.otp_callback:
            raise RuntimeError("Cursor 注册需要邮箱验证码但未提供 otp_callback")

        # 生成随机姓名和密码
        first_name = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=random.randint(4, 7))).capitalize()
        last_name = ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=random.randint(4, 7))).capitalize()
        if not password:
            password = (
                ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=2))
                + ''.join(random.choices("0123456789", k=3))
                + ''.join(random.choices("abcdefghijklmnopqrstuvwxyz", k=5))
                + '!'
            )

        self.runtime.log(f"[*] 启动 Cursor 注册: {email}")
        
        try:
            # 启动浏览器
            self.start_browser()
            
            # 构建注册 URL
            import urllib.parse as _up
            _nonce = str(uuid.uuid4())
            _state = _up.quote(json.dumps({"returnTo": "/dashboard", "nonce": _nonce}))
            _redirect = _up.quote("https://cursor.com/api/auth/callback", safe="")
            _signup_url = (
                f"{AUTH_URL}/sign-up"
                f"?client_id=client_01GS6W3C96KW4WRS6Z93JCE2RJ"
                f"&redirect_uri={_redirect}"
                f"&state={_state}"
            )
            
            self.runtime.log("[*] 打开注册页...")
            self.page.get(_signup_url)
            time.sleep(WAIT_MEDIUM_SECONDS)
            
            # 等待表单
            self.runtime.log("[*] 等待注册表单...")
            form_deadline = time.time() + 60
            form_found = False
            while time.time() < form_deadline:
                try:
                    if self.page.ele('css:input[name="firstName"], input[name="email"]', timeout=1):
                        form_found = True
                        break
                except Exception:
                    pass
                time.sleep(0.5)
            
            if not form_found:
                try:
                    page_diag = self.page.run_js("""
                        return {
                            url: location.href,
                            title: document.title || '',
                            readyState: document.readyState || '',
                            bodyPreview: ((document.body && (document.body.innerText || document.body.textContent)) || '').replace(/\s+/g, ' ').slice(0, 1200),
                            htmlPreview: (document.documentElement ? document.documentElement.outerHTML : '').slice(0, 4000)
                        };
                    """) or {}
                    self.runtime.log(f"[Debug] 注册页表单未加载诊断: {self._safe_json_dumps(page_diag)}")
                    html_preview = page_diag.get("htmlPreview") if isinstance(page_diag, dict) else ""
                    if html_preview:
                        self._write_debug_snapshot("signup_form_not_found.html", html_preview)
                except Exception as diag_e:
                    self.runtime.log(f"[Debug] 注册页表单未加载诊断失败: {diag_e}")
                raise RuntimeError("注册页未加载表单")
            
            # 填写表单 (使用 JavaScript - 参考 Kiro 成功实现)
            self.runtime.log(f"[*] 填写姓名: {first_name} {last_name}")
            name_result = self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                
                function setInputValue(input, value) {
                    if (!input || !isVisible(input)) return false;
                    input.focus();
                    input.click();
                    // 使用原生 setter 更可靠
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                    if (nativeSetter) {
                        nativeSetter.call(input, value);
                    } else {
                        input.value = value;
                    }
                    // 触发多个事件确保表单验证
                    input.dispatchEvent(new Event('input', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true, cancelable: true }));
                    return true;
                }
                
                const fn = arguments[0], ln = arguments[1];
                let fnSet = false, lnSet = false;
                
                // 尝试多种选择器找 firstName
                const fnSelectors = [
                    'input[name="firstName"]',
                    'input[name="first_name"]',
                    'input[placeholder*="名"]',
                    'input[placeholder*="First"]',
                    'input[id*="firstName"]',
                    'input[id*="first_name"]'
                ];
                for (const sel of fnSelectors) {
                    const input = document.querySelector(sel);
                    if (setInputValue(input, fn)) {
                        fnSet = true;
                        break;
                    }
                }
                
                // 尝试多种选择器找 lastName
                const lnSelectors = [
                    'input[name="lastName"]',
                    'input[name="last_name"]',
                    'input[placeholder*="姓"]',
                    'input[placeholder*="Last"]',
                    'input[id*="lastName"]',
                    'input[id*="last_name"]'
                ];
                for (const sel of lnSelectors) {
                    const input = document.querySelector(sel);
                    if (setInputValue(input, ln)) {
                        lnSet = true;
                        break;
                    }
                }
                
                return { firstName: fnSet, lastName: lnSet };
            """, first_name, last_name)
            self.runtime.log(f"[*] 姓名填写结果: {name_result}")
            time.sleep(0.8)
            
            self.runtime.log(f"[*] 填写邮箱: {email}")
            email_result = self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                
                function setInputValue(input, value) {
                    if (!input || !isVisible(input)) return false;
                    input.focus();
                    input.click();
                    // 使用原生 setter 更可靠
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                    if (nativeSetter) {
                        nativeSetter.call(input, value);
                    } else {
                        input.value = value;
                    }
                    // 触发多个事件确保表单验证
                    input.dispatchEvent(new Event('input', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new Event('change', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, cancelable: true }));
                    input.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true, cancelable: true }));
                    return true;
                }
                
                const email = arguments[0];
                
                // 尝试多种选择器
                const selectors = [
                    'input[name="email"]',
                    'input[type="email"]',
                    'input[placeholder*="邮箱"]',
                    'input[placeholder*="email"]',
                    'input[placeholder*="Email"]',
                    'input[id*="email"]'
                ];
                
                for (const sel of selectors) {
                    const input = document.querySelector(sel);
                    if (setInputValue(input, email)) {
                        return { success: true, selector: sel };
                    }
                }
                
                return { success: false, selector: null };
            """, email)
            self.runtime.log(f"[*] 邮箱填写结果: {email_result}")
            
            if not email_result.get('success'):
                raise RuntimeError("无法填写邮箱输入框")
            
            time.sleep(0.8)
            
            # 验证表单值是否正确设置
            self.runtime.log("[*] 验证表单值...")
            verify_result = self.page.run_js("""
                const fnInput = document.querySelector('input[name="firstName"], input[name="first_name"]');
                const lnInput = document.querySelector('input[name="lastName"], input[name="last_name"]');
                const emailInput = document.querySelector('input[name="email"], input[type="email"]');
                
                return {
                    firstName: fnInput ? fnInput.value : null,
                    lastName: lnInput ? lnInput.value : null,
                    email: emailInput ? emailInput.value : null,
                    firstNameEmpty: fnInput ? (fnInput.value === '') : true,
                    lastNameEmpty: lnInput ? (lnInput.value === '') : true,
                    emailEmpty: emailInput ? (emailInput.value === '') : true
                };
            """)
            
            self.runtime.log(f"[*] 表单验证结果: {verify_result}")
            
            # 如果值未设置，重试一次
            if verify_result.get('emailEmpty') or (verify_result.get('firstNameEmpty') and verify_result.get('lastNameEmpty')):
                self.runtime.log("[!] 表单值未正确设置，尝试重填...")
                time.sleep(0.5)
                # 重填一次
                self.page.run_js("""
                    const fn = arguments[0], ln = arguments[1], email = arguments[2];
                    const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                    
                    function setValue(input, val) {
                        if (!input) return;
                        input.focus();
                        input.click();
                        if (nativeSetter) nativeSetter.call(input, val);
                        else input.value = val;
                        input.dispatchEvent(new Event('input', { bubbles: true }));
                        input.dispatchEvent(new Event('change', { bubbles: true }));
                    }
                    
                    setValue(document.querySelector('input[name="firstName"], input[name="first_name"]'), fn);
                    setValue(document.querySelector('input[name="lastName"], input[name="last_name"]'), ln);
                    setValue(document.querySelector('input[name="email"], input[type="email"]'), email);
                """, first_name, last_name, email)
                time.sleep(0.5)
            
            # 点击 Continue (参考 Kiro 成功实现)
            self.runtime.log("[*] 点击 Continue...")
            continue_result = self.page.run_js("""
                function isVisible(node) {
                    if (!node) return false;
                    const style = window.getComputedStyle(node);
                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                    const rect = node.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                }
                
                // 查找继续按钮（参考 Kiro 成功实现的选择器）
                const selectors = [
                    'button[data-testid="test-primary-button"]',
                    'button[data-action-button-primary="true"]',
                    'button[type="submit"]',
                    'button:has-text("Continue")',
                    'button:has-text("继续")',
                    'button:has-text("Next")',
                    'button:has-text("Sign up")'
                ];
                
                for (const sel of selectors) {
                    let btn;
                    if (sel.includes(':has-text(')) {
                        const text = sel.match(/:has-text\("([^"]+)"\)/)[1];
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
                        btn.scrollIntoView({ behavior: 'smooth', block: 'center' });
                        btn.focus();
                        btn.click();
                        return { clicked: true, selector: sel, text: btn.innerText || btn.textContent || '' };
                    }
                }
                
                return { clicked: false, selector: null, text: '' };
            """)
            
            if continue_result.get('clicked'):
                self.runtime.log(f"[*] Continue 按钮点击成功: {continue_result.get('text', '')}")
                time.sleep(WAIT_MEDIUM_SECONDS)
            else:
                self.runtime.log("[!] JavaScript 点击失败，尝试 DrissionPage 方式...")
                # 尝试通过 DrissionPage ele
                try:
                    for sel in ['css:button[type="submit"]', 'css:button[data-action-button-primary="true"]', 'css:button']:
                        btn = self.page.ele(sel, timeout=2)
                        if btn and self._element_is_visible(btn) and self._element_is_enabled(btn):
                            btn.click()
                            self.runtime.log(f"[*] DrissionPage 点击成功: {sel}")
                            time.sleep(WAIT_MEDIUM_SECONDS)
                            break
                except Exception as e:
                    self.runtime.log(f"[!] DrissionPage 点击也失败: {e}")
            
            # Turnstile 处理 (基于 Grok 成功案例) - 循环处理直到成功或超时
            self.runtime.log("[*] 处理 Turnstile...")
            ts_deadline = time.time() + 45  # 旧值 120s，过慢；缩短整体等待上限
            turnstile_passed = False
            token_attempts = 0
            max_token_attempts = 2  # 最多尝试 2 次获取 token
            
            while time.time() < ts_deadline and not turnstile_passed:
                # 检查是否已进入验证码页
                if self.page.ele('css:input[name="otp"], input[name="code"]', timeout=0.5):
                    self.runtime.log("[*] ✅ 已跳转到验证码页，Turnstile 已通过")
                    turnstile_passed = True
                    break
                
                # 检查是否在密码设置页
                if self.page.run_js("""
                    return !!(document.querySelector('input[type="password"]') || 
                              document.body.innerText.includes('创建密码') ||
                              document.body.innerText.includes('设置密码'));
                """):
                    self.runtime.log("[*] ✅ 已跳转到密码设置页，Turnstile 已通过")
                    turnstile_passed = True
                    break
                
                # 检测 Turnstile 挑战
                content = self.page.html.lower()
                has_challenge = any(s in content for s in ["confirm you are human", "turnstile", "请验证您是真人", "确认您是真人", "安全验证"])
                
                if has_challenge:
                    token_attempts += 1
                    if token_attempts > max_token_attempts:
                        self.runtime.log(f"[!] 已达到最大尝试次数 ({max_token_attempts})，跳过 Turnstile")
                        break
                    
                    self.runtime.log(f"[*] 检测到 Turnstile 挑战，第 {token_attempts}/{max_token_attempts} 次尝试...")
                    
                    # 尝试获取 token
                    token = self.get_turnstile_token()
                    
                    if token == "skip":
                        self.runtime.log("[*] ✅ Turnstile 已通过（页面跳转）")
                        turnstile_passed = True
                        break
                    elif token:
                        self.runtime.log(f"[*] 获取到 Turnstile token，注入并继续...")
                        self.inject_turnstile(token)
                        time.sleep(2)
                        # 点击 Continue 提交
                        self.page.run_js("""
                            const btn = Array.from(document.querySelectorAll('button')).find(b => {
                                const t = (b.innerText || b.textContent || '').toLowerCase();
                                return t.includes('continue') || t.includes('next') || t.includes('继续');
                            });
                            if(btn && !btn.disabled) btn.click();
                        """)
                        time.sleep(3)
                        # 继续循环检测是否已通过
                        continue
                    else:
                        self.runtime.log("[!] 未能获取 Turnstile token，2秒后重试...")
                        time.sleep(2)
                        continue
                else:
                    # 没有检测到挑战，可能是已通过或页面加载中
                    self.runtime.log("[*] 未检测到 Turnstile 挑战，等待页面加载...")
                    time.sleep(2)
            
            if not turnstile_passed and token_attempts >= max_token_attempts:
                self.runtime.log("[!] Turnstile 处理达到最大尝试次数，继续后续步骤...")
            
            # 密码设置 - 使用 JavaScript 可靠填写
            try:
                # 首先检测是否在密码设置页
                has_password_page = self.page.run_js("""
                    return !!(document.querySelector('input[type="password"]') || 
                              document.querySelector('input[placeholder*="密码"]') ||
                              document.querySelector('input[placeholder*="password"]') ||
                              document.body.innerText.includes('创建密码') ||
                              document.body.innerText.includes('设置密码'));
                """)
                
                if has_password_page:
                    self.runtime.log(f"[*] 检测到密码设置页，准备填写密码: {password[:3]}***")
                    
                    # 等待页面完全加载
                    time.sleep(1)
                    
                    # 使用 JavaScript 填写密码（参考表单填写的成功经验）
                    pwd_result = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }
                        
                        function setInputValue(input, value) {
                            if (!input || !isVisible(input)) return false;
                            input.focus();
                            input.click();
                            const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
                            if (nativeSetter) nativeSetter.call(input, value);
                            else input.value = value;
                            input.dispatchEvent(new Event('input', { bubbles: true, cancelable: true }));
                            input.dispatchEvent(new Event('change', { bubbles: true, cancelable: true }));
                            input.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, cancelable: true }));
                            input.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true, cancelable: true }));
                            return true;
                        }
                        
                        const password = arguments[0];
                        const selectors = [
                            'input[type="password"]',
                            'input[placeholder*="密码"]',
                            'input[placeholder*="password"]',
                            'input[name*="password"]',
                            'input[id*="password"]'
                        ];
                        
                        for (const sel of selectors) {
                            const input = document.querySelector(sel);
                            if (setInputValue(input, password)) {
                                return { success: true, selector: sel };
                            }
                        }
                        return { success: false, selector: null };
                    """, password)
                    
                    self.runtime.log(f"[*] 密码填写结果: {pwd_result}")
                    
                    # 触发密码输入框的 blur 事件，确保验证触发
                    self.page.run_js("""
                        const passwordInput = document.querySelector('input[type="password"]');
                        if (passwordInput) {
                            passwordInput.blur();
                            passwordInput.dispatchEvent(new Event('blur', { bubbles: true }));
                        }
                    """)
                    
                    # 等待密码验证完成
                    time.sleep(1.5)
                    
                    # 点击继续/提交按钮 - 增强选择器和重试机制
                    max_button_attempts = 5
                    button_clicked = False
                    
                    for attempt in range(max_button_attempts):
                        self.runtime.log(f"[*] 尝试点击密码提交按钮 (第 {attempt+1}/{max_button_attempts} 次)...")
                        
                        # 先检查按钮状态
                        button_status = self.page.run_js("""
                            function isVisible(node) {
                                if (!node) return false;
                                const style = window.getComputedStyle(node);
                                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                const rect = node.getBoundingClientRect();
                                return rect.width > 0 && rect.height > 0;
                            }
                            
                            const buttons = document.querySelectorAll('button');
                            const info = [];
                            for (const btn of buttons) {
                                const text = (btn.innerText || btn.textContent || '').trim();
                                const visible = isVisible(btn);
                                const disabled = btn.disabled;
                                if (visible && text) {
                                    info.push({ text: text.substring(0, 30), disabled: disabled });
                                }
                            }
                            return info;
                        """)
                        self.runtime.log(f"[*] 页面按钮状态: {button_status}")
                        
                        continue_clicked = self.page.run_js("""
                            function isVisible(node) {
                                if (!node) return false;
                                const style = window.getComputedStyle(node);
                                if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                                const rect = node.getBoundingClientRect();
                                return rect.width > 0 && rect.height > 0;
                            }
                            
                            // 尝试多种选择器
                            const selectors = [
                                'button[type="submit"]',
                                'button[data-testid="test-primary-button"]',
                                'button[data-action-button-primary="true"]',
                                'button',
                                'input[type="submit"]'
                            ];
                            
                            for (const sel of selectors) {
                                const buttons = document.querySelectorAll(sel);
                                for (const btn of buttons) {
                                    if (!isVisible(btn) || btn.disabled) continue;
                                    const text = (btn.innerText || btn.textContent || btn.value || '').toLowerCase();
                                    if (text.includes('继续') || text.includes('continue') || text.includes('next') || text.includes('提交') || text.includes('sign up') || text.includes('create') || text.includes('set password')) {
                                        btn.scrollIntoView({ behavior: 'smooth', block: 'center' });
                                        btn.focus();
                                        btn.click();
                                        return { clicked: true, text: text, selector: sel };
                                    }
                                }
                            }
                            
                            // 如果没找到，尝试点击第一个可见按钮
                            const allButtons = document.querySelectorAll('button:not([disabled])');
                            for (const btn of allButtons) {
                                if (isVisible(btn)) {
                                    btn.scrollIntoView({ behavior: 'smooth', block: 'center' });
                                    btn.focus();
                                    btn.click();
                                    return { clicked: true, text: 'fallback-button', selector: 'fallback' };
                                }
                            }
                            
                            return { clicked: false, text: '', selector: '' };
                        """)
                        
                        if continue_clicked.get('clicked'):
                            self.runtime.log(f"[*] ✅ 密码提交按钮点击成功: {continue_clicked.get('text', '')} (selector: {continue_clicked.get('selector', '')})")
                            button_clicked = True
                            break
                        else:
                            self.runtime.log(f"[!] 第 {attempt+1} 次按钮点击失败，等待 1 秒后重试...")
                            time.sleep(1)
                    
                    if not button_clicked:
                        self.runtime.log("[!] 所有按钮点击尝试失败，尝试表单提交...")
                        # 尝试表单提交
                        form_submitted = self.page.run_js("""
                            const form = document.querySelector('form');
                            if (form) {
                                form.requestSubmit();
                                return true;
                            }
                            return false;
                        """)
                        if form_submitted:
                            self.runtime.log("[*] 表单提交成功")
                        else:
                            self.runtime.log("[!] 表单提交也失败")
                    
                    time.sleep(3)  # 等待密码提交后的页面跳转
            except Exception as e:
                self.runtime.log(f"[!] 密码设置失败: {e}")

            email_verification_ready = self._wait_for_email_verification_page(timeout=8)
            if not email_verification_ready:
                self.runtime.log(f"[Debug] 密码提交后 8s 内未进入邮箱验证码页，当前 URL: {self.page.url}")
                try:
                    page_diag = self.page.run_js("""
                        return {
                            url: location.href,
                            title: document.title || '',
                            readyState: document.readyState || '',
                            bodyPreview: ((document.body && (document.body.innerText || document.body.textContent)) || '').replace(/\s+/g, ' ').slice(0, 1200),
                            htmlPreview: (document.documentElement ? document.documentElement.outerHTML : '').slice(0, 4000)
                        };
                    """) or {}
                    self.runtime.log(f"[Debug] 未进入邮箱验证码页诊断: {self._safe_json_dumps(page_diag)}")
                    html_preview = page_diag.get("htmlPreview") if isinstance(page_diag, dict) else ""
                    if html_preview:
                        self._write_debug_snapshot("email_verification_not_reached.html", html_preview)
                except Exception as diag_e:
                    self.runtime.log(f"[Debug] 邮箱验证码页前置诊断失败: {diag_e}")
                raise RuntimeError(f"密码提交后未进入邮箱验证码页 (url={self.page.url})")
            
            # 手机号验证
            try:
                phone_input = self.page.ele('css:input[type="tel"]', timeout=4)
                if phone_input and self._element_is_visible(phone_input) and self.phone_callback:
                    phone_number = self.phone_callback()
                    if phone_number:
                        self.runtime.log(f"[*] 填写手机号: {phone_number[:4]}****")
                        phone_input.click()
                        phone_input.input(phone_number)
                        self.page.run_js("const btn = Array.from(document.querySelectorAll('button')).find(b => (b.innerText||'').toLowerCase().includes('continue')); if(btn) btn.click();")
                        time.sleep(3)
                        # 等待短信验证码
                        try:
                            self.page.ele('css:input[autocomplete="one-time-code"]', timeout=30)
                            sms_code = self.phone_callback()
                            if sms_code:
                                self.runtime.log(f"[*] 填写短信验证码: {sms_code}")
                                for digit in str(sms_code).strip():
                                    self.page.keyboard.press(digit)
                                    time.sleep(0.1)
                                self.page.keyboard.press("Enter")
                                time.sleep(3)
                        except Exception as e:
                            self.runtime.log(f"[!] 短信验证码处理失败: {e}")
            except Exception:
                pass
            
            # 邮箱验证码
            self.runtime.log("[*] 等待邮箱验证码输入框...")
            
            # === 获取旧邮件快照（在进入验证码界面前） ===
            # 新注册链路统一走 otp_callback，不再依赖 runtime.email_service。
            # 这里仅做状态日志，避免误报“未配置邮箱服务”。
            self.runtime.log("[*] 获取旧邮件快照...")
            try:
                if self.otp_callback:
                    self.runtime.log("[*] 已检测到统一 otp_callback，邮件拉取将通过注册框架处理")
                else:
                    self.runtime.log("[!] 未配置 otp_callback，后续无法拉取邮箱验证码")
            except Exception as e:
                self.runtime.log(f"[!] 邮件快照预检查失败: {e}")
            
            # === 增强验证码输入框检测 ===
            self._probe_otp_page("otp_wait_start")
            otp_deadline = time.time() + 60
            otp_input = None
            otp_probe_round = 0
            while time.time() < otp_deadline:
                otp_probe_round += 1
                if otp_probe_round in (1, 5, 10, 20, 40):
                    self._probe_otp_page(f"otp_wait_round_{otp_probe_round}")
                # 使用 JavaScript 检测，更可靠
                try:
                    otp_found = self.page.run_js("""
                        function isVisible(node) {
                            if (!node) return false;
                            const style = window.getComputedStyle(node);
                            if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
                            const rect = node.getBoundingClientRect();
                            return rect.width > 0 && rect.height > 0;
                        }

                        // 清理旧标记，避免上一轮残留
                        for (const el of document.querySelectorAll('[data-qclaw-otp-target="1"]')) {
                            el.removeAttribute('data-qclaw-otp-target');
                        }

                        const bodyText = (document.body && document.body.innerText ? document.body.innerText : '').toLowerCase();
                        const url = location.href.toLowerCase();
                        const onOtpPage = url.includes('email-verification') || bodyText.includes('验证您的邮箱') || bodyText.includes('verification code') || bodyText.includes('one-time code');
                        if (!onOtpPage) {
                            return { found: false, selector: '', placeholder: '', score: 0, marked: false, reason: 'not_on_otp_page', url };
                        }

                        const candidates = [];
                        const selectors = [
                            'input[autocomplete="one-time-code"]',
                            'input[name="otp"]',
                            'input[name="code"]',
                            'input[inputmode="numeric"]',
                            'input[type="text"]',
                            'input'
                        ];

                        for (const sel of selectors) {
                            const inputs = document.querySelectorAll(sel);
                            for (const input of inputs) {
                                if (!isVisible(input)) continue;
                                const placeholder = (input.placeholder || '').toLowerCase();
                                const name = (input.name || '').toLowerCase();
                                const id = (input.id || '').toLowerCase();
                                const autocomplete = (input.autocomplete || '').toLowerCase();
                                const inputMode = (input.inputMode || '').toLowerCase();
                                const ariaLabel = (input.getAttribute('aria-label') || '').toLowerCase();
                                const maxLength = parseInt(input.getAttribute('maxlength') || '0', 10) || 0;
                                const type = (input.type || '').toLowerCase();
                                const readOnly = !!input.readOnly;
                                let score = 0;

                                if (readOnly) continue;
                                if (name === 'email' || autocomplete === 'email') continue;
                                if (type === 'hidden' || type === 'password') continue;

                                if (autocomplete.includes('one-time-code')) score += 120;
                                if (name.includes('otp') || name.includes('code')) score += 70;
                                if (id.includes('otp') || id.includes('code')) score += 60;
                                if (placeholder.includes('code') || placeholder.includes('otp') || placeholder.includes('验证')) score += 50;
                                if (ariaLabel.includes('code') || ariaLabel.includes('otp') || ariaLabel.includes('验证')) score += 40;
                                if (inputMode.includes('numeric')) score += 30;
                                if (maxLength && maxLength <= 8) score += 25;
                                if (maxLength === 1) score += 40;
                                if (type === 'text') score += 5;

                                candidates.push({
                                    sel,
                                    score,
                                    placeholder,
                                    name,
                                    id,
                                    autocomplete,
                                    inputMode,
                                    maxLength,
                                    readOnly,
                                    type,
                                });

                                input.setAttribute('data-qclaw-otp-score', String(score));
                            }
                        }

                        candidates.sort((a, b) => b.score - a.score);
                        const best = candidates[0] || null;
                        if (best && best.score >= 30) {
                            const allInputs = Array.from(document.querySelectorAll(best.sel)).filter(isVisible).filter(input => !input.readOnly && (input.type || '').toLowerCase() !== 'hidden');
                            const target = allInputs.find((input) => {
                                const placeholder = (input.placeholder || '').toLowerCase();
                                const name = (input.name || '').toLowerCase();
                                const id = (input.id || '').toLowerCase();
                                const autocomplete = (input.autocomplete || '').toLowerCase();
                                const inputMode = (input.inputMode || '').toLowerCase();
                                const maxLength = parseInt(input.getAttribute('maxlength') || '0', 10) || 0;
                                return placeholder === best.placeholder && name === best.name && id === best.id && autocomplete === best.autocomplete && inputMode === best.inputMode && maxLength === best.maxLength;
                            }) || allInputs[0];
                            if (target) {
                                target.setAttribute('data-qclaw-otp-target', '1');
                                return {
                                    found: true,
                                    selector: best.sel,
                                    placeholder: best.placeholder,
                                    score: best.score,
                                    marked: true,
                                    reason: 'otp_candidate_selected',
                                };
                            }
                        }

                        // OTP 页面兜底：优先选 numeric/maxlength=1 的可见 input，而不是首个 text input
                        const fallbackInputs = Array.from(document.querySelectorAll('input')).filter(isVisible).filter(input => {
                            if (input.readOnly) return false;
                            const type = (input.type || '').toLowerCase();
                            if (type === 'hidden' || type === 'password') return false;
                            const autocomplete = (input.autocomplete || '').toLowerCase();
                            const inputMode = (input.inputMode || '').toLowerCase();
                            const maxLength = parseInt(input.getAttribute('maxlength') || '0', 10) || 0;
                            return autocomplete.includes('one-time-code') || inputMode.includes('numeric') || maxLength === 1;
                        });
                        const firstVisible = fallbackInputs[0];
                        if (firstVisible) {
                            firstVisible.setAttribute('data-qclaw-otp-target', '1');
                            return {
                                found: true,
                                selector: 'fallback',
                                placeholder: firstVisible.placeholder || '',
                                score: 0,
                                marked: true,
                                reason: 'otp_fallback_numeric_or_single_char',
                            };
                        }

                        return { found: false, selector: '', placeholder: '', score: 0, marked: false, reason: 'no_otp_candidate' };
                    """)
                    
                    if otp_found and otp_found.get('found'):
                        selector = otp_found.get('selector')
                        score = otp_found.get('score')
                        self.runtime.log(f"[*] 找到验证码输入框: selector={selector}, placeholder={otp_found.get('placeholder')}, score={score}, round={otp_probe_round}")
                        self.runtime.log(f"[Debug] OTP 候选结果: {self._safe_json_dumps(otp_found)}")

                        try:
                            otp_input = self.page.ele('css:input[data-qclaw-otp-target="1"]', timeout=1)
                            if otp_input and self._element_is_visible(otp_input):
                                self.runtime.log("[*] 已通过 data-qclaw-otp-target 精确定位验证码输入框")
                        except Exception:
                            otp_input = None

                        if not otp_input and selector and selector != 'fallback':
                            try:
                                otp_input = self.page.ele(f"css:{selector}", timeout=1)
                            except Exception:
                                otp_input = None

                        if not otp_input:
                            for fallback_sel in [
                                'css:input[autocomplete="one-time-code"]',
                                'css:input[name="otp"]',
                                'css:input[name="code"]',
                                'css:input[type="text"]',
                                'css:input',
                            ]:
                                try:
                                    candidates = self.page.eles(fallback_sel, timeout=1) or []
                                except Exception:
                                    candidates = []
                                for candidate in candidates:
                                    try:
                                        if candidate and self._element_is_visible(candidate):
                                            otp_input = candidate
                                            self.runtime.log(f"[*] fallback 输入框定位成功: {fallback_sel}")
                                            break
                                    except Exception:
                                        pass
                                if otp_input:
                                    break

                        if otp_input:
                            try:
                                otp_meta = self.page.run_js("""
                                    const el = document.querySelector('input[data-qclaw-otp-target="1"]');
                                    if (!el) return null;
                                    const rect = el.getBoundingClientRect();
                                    return {
                                        tag: el.tagName,
                                        type: el.type || '',
                                        name: el.name || '',
                                        id: el.id || '',
                                        placeholder: el.placeholder || '',
                                        autocomplete: el.autocomplete || '',
                                        inputMode: el.inputMode || '',
                                        disabled: !!el.disabled,
                                        readOnly: !!el.readOnly,
                                        valueLen: (el.value || '').length,
                                        rect: {x: rect.x, y: rect.y, width: rect.width, height: rect.height},
                                        active: document.activeElement === el
                                    };
                                """)
                                self.runtime.log(f"[Debug] OTP 输入框元信息: {self._safe_json_dumps(otp_meta)}")
                            except Exception as e:
                                self.runtime.log(f"[Debug] 获取 OTP 输入框元信息失败: {e}")

                        if otp_input and self._element_is_visible(otp_input):
                            break
                except Exception as e:
                    self.runtime.log(f"[Debug] JS 检测验证码输入框失败: {e}")
                
                # 备用方法：使用 DrissionPage 选择器
                for sel in ['css:input[name="otp"]', 'css:input[name="code"]', 'css:input[autocomplete="one-time-code"]', 'css:input[type="text"]']:
                    try:
                        ele = self.page.ele(sel, timeout=1)
                        if ele and self._element_is_visible(ele):
                            otp_input = ele
                            self.runtime.log(f"[*] 找到验证码输入框 (DrissionPage): {sel}")
                            break
                    except Exception:
                        pass
                if otp_input:
                    break
                time.sleep(1)
            
            if not otp_input:
                # 最后尝试：获取当前页面截图用于调试
                try:
                    self.runtime.log(f"[!] 未找到验证码输入框，当前 URL: {self.page.url}")
                    self._probe_otp_page("otp_wait_timeout")
                    self.runtime.log("[!] 尝试获取页面 HTML 用于调试...")
                    page_html = self.page.html
                    self.runtime.log(f"[!] 页面 HTML 预览: {page_html[:500]}")
                    self._write_debug_snapshot("otp_wait_timeout_page.html", page_html)
                except Exception:
                    pass
                raise RuntimeError(f"未出现验证码输入框 (url={self.page.url})")
            
            # 获取并填写验证码
            self.runtime.log("[*] 等待邮箱验证码...")
            if not self.otp_callback:
                raise RuntimeError("未配置 otp_callback，无法拉取邮箱验证码")

            def _fetch_otp_once(stage: str):
                otp_fetch_started = time.time()
                self.runtime.log(f"[Debug] 即将调用 otp_callback() 拉取邮箱验证码 ({stage})")
                _otp = None
                _otp_error = None
                try:
                    _otp = self.otp_callback()
                except Exception as e:
                    _otp_error = e
                _otp_fetch_elapsed = round(time.time() - otp_fetch_started, 2)
                if _otp_error is not None:
                    self.runtime.log(f"[Debug] otp_callback() 调用异常，耗时 {_otp_fetch_elapsed}s ({stage}): {_otp_error}")
                    raise RuntimeError(f"otp_callback 调用失败: {_otp_error}")
                otp_repr = str(_otp) if _otp is not None else "None"
                otp_masked = otp_repr if len(otp_repr) <= 2 else (otp_repr[:1] + "*" * max(0, len(otp_repr) - 2) + otp_repr[-1:])
                otp_len = len(otp_repr.strip()) if isinstance(otp_repr, str) else len(otp_repr)
                self.runtime.log(f"[Debug] otp_callback() 返回完成，耗时 {_otp_fetch_elapsed}s，阶段={stage}，类型={type(_otp).__name__}，长度={otp_len}，值(脱敏)={otp_masked}")
                return _otp

            otp = _fetch_otp_once("first_attempt")
            if not otp:
                self._probe_otp_page("otp_fetch_empty_first_attempt")
                self.runtime.log("[!] 首次未获取到验证码，尝试点击“立即重发”后再次拉取")
                resend_clicked = self._click_resend_email_code()
                if resend_clicked:
                    time.sleep(5)
                    self._probe_otp_page("otp_after_resend_click")
                    otp = _fetch_otp_once("after_resend")
                if not otp:
                    self._probe_otp_page("otp_fetch_empty")
                    raise RuntimeError("未获取到验证码")
            
            self.runtime.log(f"[*] 填写验证码: {otp}")
            try:
                otp_input.click()
                time.sleep(0.3)
                self.runtime.log("[Debug] 已点击 OTP 输入框，准备逐位输入")
            except Exception as e:
                self.runtime.log(f"[Debug] 点击 OTP 输入框失败: {e}")

            for idx, digit in enumerate(str(otp).strip(), 1):
                self.page.keyboard.press(digit)
                self.runtime.log(f"[Debug] 已输入第 {idx} 位验证码")
                time.sleep(random.uniform(0.08, 0.2))
            time.sleep(1)
            self._log_post_otp_state("otp_after_type_before_enter")
            
            if "email-verification" in self.page.url:
                self.runtime.log("[Debug] 页面仍在 email-verification，发送 Enter 触发提交")
                self.page.keyboard.press("Enter")
                time.sleep(1)
                self._log_post_otp_state("otp_after_enter")
            
            # 等待跳转到 cursor.com
            self.runtime.log("[*] 等待跳转到 cursor.com...")
            redirect_deadline = time.time() + 30
            while time.time() < redirect_deadline:
                if "cursor.com" in self.page.url:
                    self.runtime.log(f"[*] 已跳转到: {self.page.url}")
                    break
                time.sleep(1)
            
            time.sleep(3)
            
            # 获取 Session Token
            self.runtime.log("[*] 获取 WorkosCursorSessionToken...")
            tok = self.wait_for_token(timeout=60)
            
            if not tok:
                self.runtime.log("[*] 刷新页面...")
                self.page.refresh()
                time.sleep(3)
                tok = self.wait_for_token(timeout=30)
            
            if not tok:
                self.runtime.log("[*] 访问 dashboard...")
                self.page.get("https://cursor.com/dashboard")
                time.sleep(5)
                tok = self.wait_for_token(timeout=30)
            
            if not tok:
                raise RuntimeError("未获取到 WorkosCursorSessionToken")
            
            # 获取用户信息
            from platforms.cursor.switch import get_cursor_user_info
            user_info = get_cursor_user_info(tok) or {}
            resolved_email = user_info.get("email", email)
            
            self.runtime.log(f"[*] 注册成功: {resolved_email}")
            return {
                "email": resolved_email,
                "password": password,
                "token": tok,
            }
            
        except Exception as e:
            error_msg = str(e).lower()
            if "browser has been closed" in error_msg or "target page" in error_msg:
                raise RuntimeError(f"浏览器被异常关闭: {e}")
            raise
        finally:
            self.stop_browser()

    def run_in_subprocess(self, email: str, password: str = "") -> dict:
        """在子进程中运行注册"""
        import subprocess
        import json
        
        self.runtime.log(f"[*] 使用子进程隔离运行注册: {email}")
        
        worker_script = os.path.join(os.path.dirname(__file__), "drission_worker_subprocess.py")
        
        cmd = [
            sys.executable,
            worker_script,
            email,
            password or "",
            self.proxy or "",
            str(self.headless),
            str(self.runtime.root_dir)
        ]
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300,
                encoding='utf-8'
            )
            
            if result.returncode == 0 and result.stdout:
                lines = result.stdout.strip().split('\n')
                for line in reversed(lines):
                    line = line.strip()
                    if line and line.startswith('{'):
                        try:
                            data = json.loads(line)
                            if data.get("success"):
                                return data.get("result", {})
                            else:
                                error = data.get("error", "子进程返回错误")
                                raise RuntimeError(f"子进程注册失败: {error}")
                        except json.JSONDecodeError:
                            continue
                
                raise RuntimeError(f"子进程输出无效: {result.stdout[:200]}")
            else:
                stderr = result.stderr[-500:] if result.stderr else "无错误输出"
                raise RuntimeError(f"子进程退出码 {result.returncode}: {stderr}")
                
        except subprocess.TimeoutExpired:
            raise RuntimeError("子进程超时（5分钟）")
        except Exception as e:
            raise RuntimeError(f"子进程运行失败: {e}")


# 兼容性导出
CursorDrissionWorker = DrissionCursorWorker
