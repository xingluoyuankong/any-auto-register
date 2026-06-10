"""
Grok (x.ai) 可视化浏览器自动注册 - 优化版本
集成 grok-register-main 的 Cloudflare 绕过技术
"""
import os
import json
import time
import random
import secrets
import tempfile
import shutil
import logging
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from dataclasses import dataclass

try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSION_AVAILABLE = True
except ImportError:
    DRISSION_AVAILABLE = False
    print("警告: DrissionPage 未安装，可视化功能不可用")

# 常量定义 - 来自 grok-register-main 的成功配置
SIGNUP_URL = "https://accounts.x.ai/sign-up?redirect=grok-com"
ACCOUNTS_URL = "https://accounts.x.ai"

# 时间常量 - 优化后的等待策略
BROWSER_RESTART_DELAY = 0.35
PAGE_READY_RETRY_INTERVAL = 0.35
WAIT_SHORT = 0.8
WAIT_MEDIUM = 1.5
WAIT_LONG = 3.0
TURNSTILE_WAIT = 6.0
EMAIL_PAGE_TIMEOUT = 30
CODE_PAGE_TIMEOUT = 35
PROFILE_PAGE_TIMEOUT = 24
SSO_WAIT_TIMEOUT = 90

# 浏览器配置
BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-gpu",
    "--disable-dev-shm-usage",
    "--disable-software-rasterizer",
    "--disable-background-networking",
    "--disable-default-apps",
    "--disable-renderer-backgrounding",
    "--disable-popup-blocking",
    "--disable-blink-features=AutomationControlled",
    "--disable-features=VizDisplayCompositor"
]

@dataclass
class RegistrationConfig:
    """注册配置"""
    proxy: Optional[str] = None
    user_data_dir: Optional[str] = None
    headless: bool = False
    debug_port: Optional[int] = None
    extension_path: Optional[str] = None
    log_level: str = "INFO"

class TurnstilePatcher:
    """Turnstile 绕过器 - 基于 grok-register-main 的技术"""
    
    @staticmethod
    def create_extension() -> str:
        """创建 Turnstile 绕过扩展"""
        # 创建临时目录
        ext_dir = tempfile.mkdtemp(prefix="turnstile_patch_")
        
        # 创建 manifest.json
        manifest = {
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
        
        manifest_path = os.path.join(ext_dir, "manifest.json")
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2)
        
        # 创建 script.js - 核心绕过逻辑
        script_js = """
function getRandomInt(min, max) {
    return Math.floor(Math.random() * (max - min + 1)) + min;
}

// 随机化鼠标坐标以绕过检测
let screenX = getRandomInt(800, 1200);
let screenY = getRandomInt(400, 600);

Object.defineProperty(MouseEvent.prototype, 'screenX', { value: screenX });
Object.defineProperty(MouseEvent.prototype, 'screenY', { value: screenY });

// 额外的反检测措施
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
"""
        
        script_path = os.path.join(ext_dir, "script.js")
        with open(script_path, 'w', encoding='utf-8') as f:
            f.write(script_js)
        
        return ext_dir
    
    @staticmethod
    def solve_turnstile(page) -> Optional[str]:
        """解决 Turnstile 挑战"""
        try:
            # 重置 turnstile
            page.run_js("try { turnstile.reset() } catch(e) { }")
            
            # 尝试获取响应
            for attempt in range(15):
                try:
                    response = page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                    if response:
                        return response
                    
                    # 深度访问 iframe 和 shadow DOM
                    challenge_input = page.ele("@name=cf-turnstile-response")
                    if challenge_input:
                        parent = challenge_input.parent()
                        if parent and hasattr(parent, 'shadow_root'):
                            iframe = parent.shadow_root.ele("tag:iframe")
                            if iframe:
                                # 设置随机坐标
                                iframe.run_js("""
                                    window.dtp = 1; 
                                    Object.defineProperty(MouseEvent.prototype, 'screenX', { value: 900 }); 
                                    Object.defineProperty(MouseEvent.prototype, 'screenY', { value: 500 });
                                """)
                                # 点击验证
                                body = iframe.ele("tag:body")
                                if body and hasattr(body, 'shadow_root'):
                                    input_elem = body.shadow_root.ele("tag:input")
                                    if input_elem:
                                        input_elem.click()
                
                except Exception:
                    pass
                
                time.sleep(WAIT_SHORT)
            
            return None
        except Exception:
            return None

class GrokVisualRegisterOptimized:
    """Grok 可视化注册器 - 优化版本"""
    
    def __init__(self, config: RegistrationConfig, log_fn=print):
        if not DRISSION_AVAILABLE:
            raise ImportError("DrissionPage 未安装，无法使用可视化功能")
        
        self.config = config
        self.log = log_fn
        self.browser: Optional[Chromium] = None
        self.page = None
        self.temp_dir = None
        self.extension_dir = None
        self._setup_logging()
    
    def _setup_logging(self):
        """设置日志"""
        self.logger = logging.getLogger(f"GrokVisualRegister_{id(self)}")
        self.logger.setLevel(getattr(logging, self.config.log_level.upper()))
        
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s | %(levelname)s | %(message)s')
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
    
    def _create_browser_options(self) -> ChromiumOptions:
        """创建浏览器选项 - 集成 grok-register-main 的成功配置"""
        options = ChromiumOptions()
        
        # 添加基础参数
        for arg in BROWSER_ARGS:
            options.set_argument(arg)
        
        # 设置用户代理
        options.set_user_agent(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        
        # 设置代理
        if self.config.proxy:
            options.set_proxy(self.config.proxy)
        
        # 设置调试端口
        if self.config.debug_port:
            options.set_local_port(self.config.debug_port)
        else:
            import socket
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                sock.bind(("127.0.0.1", 0))
                debug_port = sock.getsockname()[1]
                options.set_local_port(debug_port)
        
        # 设置用户数据目录
        if self.config.user_data_dir:
            options.set_user_data_path(self.config.user_data_dir)
        else:
            self.temp_dir = tempfile.mkdtemp(prefix="grok_visual_")
            options.set_user_data_path(self.temp_dir)
        
        # 添加 Turnstile 绕过扩展
        self.extension_dir = TurnstilePatcher.create_extension()
        options.add_extension(self.extension_dir)
        
        # 设置超时
        options.set_timeouts(base=1)
        
        return options
    
    def start_browser(self) -> bool:
        """启动浏览器"""
        try:
            self.log("🚀 启动优化版浏览器...")
            
            # 创建浏览器选项
            options = self._create_browser_options()
            
            # 启动浏览器
            self.browser = Chromium(options)
            
            # 获取页面
            tabs = self.browser.get_tabs()
            self.page = tabs[-1] if tabs else self.browser.new_tab()
            
            self.log(f"✅ 浏览器启动成功 | 调试端口: {options.arguments.get('--remote-debugging-port', 'N/A')}")
            return True
            
        except Exception as e:
            self.log(f"❌ 浏览器启动失败: {e}")
            return False
    
    def stop_browser(self):
        """停止浏览器"""
        try:
            if self.browser:
                self.browser.quit()
                self.browser = None
            
            # 清理临时目录
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            
            # 清理扩展目录
            if self.extension_dir and os.path.exists(self.extension_dir):
                shutil.rmtree(self.extension_dir, ignore_errors=True)
                
            self.log("✅ 浏览器已停止并清理")
            
        except Exception as e:
            self.log(f"⚠️ 清理异常: {e}")
    
    def _has_email_form(self) -> bool:
        """检测邮箱输入表单"""
        try:
            return bool(
                self.page.run_js("""
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}
return !!Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
                """)
            )
        except Exception:
            return False
    
    def _has_verify_form(self) -> bool:
        """检测验证码输入表单"""
        try:
            return bool(
                self.page.run_js("""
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
                """)
            )
        except Exception:
            return False
    
    def _has_profile_form(self) -> bool:
        """检测个人资料表单"""
        try:
            return bool(
                self.page.run_js("""
const givenInput = document.querySelector('input[data-testid="givenName"], input[name="givenName"], input[autocomplete="given-name"]');
const familyInput = document.querySelector('input[data-testid="familyName"], input[name="familyName"], input[autocomplete="family-name"]');
const passwordInput = document.querySelector('input[data-testid="password"], input[name="password"], input[type="password"]');
return !!(givenInput && familyInput && passwordInput);
                """)
            )
        except Exception:
            return False
    
    def open_signup_page(self) -> bool:
        """打开注册页面"""
        self.log("📄 正在打开注册页面...")
        
        for attempt in range(3):
            try:
                self.page.get(SIGNUP_URL)
                time.sleep(WAIT_MEDIUM)
                
                if self._has_email_form():
                    self.log("✅ 注册页面加载成功")
                    return True
                
                # 尝试点击邮箱注册按钮
                self._click_email_signup_button()
                time.sleep(WAIT_MEDIUM)
                
                if self._has_email_form():
                    self.log("✅ 注册页面加载成功")
                    return True
                
            except Exception as e:
                self.log(f"⚠️ 尝试 {attempt + 1} 失败: {e}")
                if attempt < 2:
                    self.restart_browser("signup_retry")
        
        return False
    
    def _click_email_signup_button(self) -> bool:
        """点击邮箱注册按钮"""
        try:
            return bool(
                self.page.run_js("""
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
    const text = (node.innerText || node.textContent || '').replace(/\\s+/g, '').toLowerCase();
    return text.includes('使用邮箱注册') || text.includes('signupwithemail') || text.includes('signupemail') || text.includes('continuewithemail') || text.includes('email');
});
if (!target) return false;
target.click();
return true;
                """)
            )
        except Exception:
            return False
    
    def fill_email_and_submit(self, email: str) -> bool:
        """填写邮箱并提交"""
        self.log(f"📧 正在填写邮箱: {email}")
        
        # 填写邮箱
        for attempt in range(20):
            try:
                result = self.page.run_js("""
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
                
                if result == "filled":
                    break
                    
            except Exception:
                pass
            
            time.sleep(0.5)
        else:
            self.log("❌ 填写邮箱失败")
            return False
        
        # 处理 Turnstile
        turnstile_state = self.page.run_js("""
const challengeInput = document.querySelector('input[name="cf-turnstile-response"]');
if (!challengeInput) return 'not-found';
return challengeInput.value ? 'ready' : 'pending';
        """)
        
        if turnstile_state == "pending":
            self.log("🔧 正在解决 Turnstile 挑战...")
            token = TurnstilePatcher.solve_turnstile(self.page)
            if token:
                self.page.run_js(
                    "arguments[0].value = arguments[1]", 
                    self.page.ele('@name=cf-turnstile-response'), 
                    token
                )
                self.log("✅ Turnstile 已解决")
                time.sleep(TURNSTILE_WAIT)
        
        # 点击提交按钮
        clicked = self.page.run_js("""
const buttons = Array.from(document.querySelectorAll('button'));
const submitBtn = buttons.find((n) => {
    const text = (n.innerText || n.textContent || '').replace(/\\s+/g, '');
    const t = text.toLowerCase();
    return text === '注册' || text.includes('注册') || t.includes('signup') || t.includes('sign up') || t.includes('next') || t.includes('继续');
});
if (!submitBtn || submitBtn.disabled || submitBtn.getAttribute('aria-disabled') === 'true') return false;
submitBtn.click();
return true;
        """)
        
        if clicked:
            self.log("✅ 邮箱提交成功")
            time.sleep(WAIT_LONG)
            return True
        
        return False
    
    def restart_browser(self, reason: str = "manual"):
        """重启浏览器"""
        self.log(f"🔄 重启浏览器: {reason}")
        self.stop_browser()
        time.sleep(BROWSER_RESTART_DELAY)
        return self.start_browser()
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop_browser()
    
    def fill_code_and_submit(self, code: str) -> bool:
        """填写验证码并提交"""
        self.log(f"🔢 正在填写验证码: {code}")
        clean_code = re.sub(r"[^A-Z0-9]", "", code.upper())
        
        deadline = time.time() + CODE_PAGE_TIMEOUT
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
                    self.log("✅ 验证码填写成功")
                    time.sleep(WAIT_MEDIUM)
                    
                    # 检查是否进入资料页面
                    if self._has_profile_form():
                        self.log("✅ 进入个人资料页面")
                        return True
                    
                    # 尝试点击验证按钮
                    self.page.run_js("""
const btn = Array.from(document.querySelectorAll('button')).find((n) => 
    n.innerText.includes('验证') || n.innerText.includes('Verify') || n.innerText.includes('Next')
);
if (btn) btn.click();
                    """)
                    time.sleep(WAIT_MEDIUM)
                    return True
                    
            except Exception:
                pass
            
            time.sleep(WAIT_SHORT)
        
        self.log("❌ 验证码填写超时")
        return False
    
    def fill_profile_and_submit(self) -> Dict[str, str]:
        """填写个人资料并提交"""
        self.log("👤 正在填写个人资料...")
        
        # 生成随机个人信息
        given_name = "Neo"
        family_name = "Lin"
        password = "N" + secrets.token_hex(4) + "!a7#" + secrets.token_urlsafe(6)
        
        deadline = time.time() + PROFILE_PAGE_TIMEOUT
        while time.time() < deadline:
            try:
                result = self.page.run_js("""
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
                """, given_name, family_name, password)
                
                if result == "filled":
                    self.log("✅ 个人资料填写成功")
                    time.sleep(WAIT_SHORT)
                    
                    # 检查 Turnstile
                    ts_state = self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
return c ? (c.value ? 'ready' : 'pending') : 'not-found'
                    """)
                    
                    if ts_state == "pending":
                        self.log("🔧 正在解决资料页面 Turnstile...")
                        token = TurnstilePatcher.solve_turnstile(self.page)
                        if token:
                            self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
c.value = arguments[0];
c.dispatchEvent(new Event('change', { bubbles: true }));
                            """, token)
                            self.log("✅ 资料 Turnstile 已解决")
                    
                    time.sleep(WAIT_LONG)
                    
                    # 查找并点击提交按钮
                    submit_buttons = [
                        'text:完成', 'text:Finish', 'text:Create', 'text:Sign up',
                        '@@type=submit'
                    ]
                    
                    btn = None
                    for selector in submit_buttons:
                        try:
                            btn = self.page.ele(selector, timeout=2)
                            if btn:
                                break
                        except Exception:
                            continue
                    
                    if btn:
                        try:
                            btn.wait.enabled(timeout=5)
                            btn.click(timeout=3)
                            self.log(f"✅ 已点击提交按钮: {btn.text[:20]}")
                        except Exception:
                            self.log("⚠️ 原生点击失败，尝试 JS 点击")
                            self.page.run_js("arguments[0].click()", btn)
                    else:
                        # JS 深度搜索按钮
                        clicked = self.page.run_js("""
const btns = Array.from(document.querySelectorAll('button, a, [role="button"]'));
const target = btns.find((b) => {
    const t = (b.innerText || b.textContent || '').replace(/\\s+/g, '').toLowerCase();
    return t.includes('完成') || t.includes('finish') || t.includes('createaccount') || t.includes('signup') || t.includes('create');
});
if (target) {
    target.click();
    return true;
}
return false;
                        """)
                        
                        if clicked:
                            self.log("✅ 通过 JS 搜索成功点击提交")
                        else:
                            self.log("❌ 未找到提交按钮")
                    
                    self.log(f"✅ 个人资料已提交: {given_name} {family_name}")
                    return {
                        "given_name": given_name,
                        "family_name": family_name,
                        "password": password
                    }
                
            except Exception:
                pass
            
            time.sleep(WAIT_SHORT)
        
        self.log("❌ 个人资料填写超时")
        return {}
    
    def wait_for_sso_cookie(self, timeout: int = SSO_WAIT_TIMEOUT) -> Optional[str]:
        """等待 SSO Cookie"""
        self.log(f"🍪 正在等待 SSO Cookie (超时: {timeout}s)...")
        deadline = time.time() + timeout
        
        # 记录现有 SSO 值
        existing_sso = set()
        try:
            cookies = self.page.cookies(all_info=True, all_domains=True)
            for ck in cookies:
                if ck.get("name", "").strip().lower() == "sso" and ck.get("value"):
                    existing_sso.add(ck.get("value"))
        except Exception:
            pass
        
        # 接受的域名
        accepted_domains = (".x.ai", "x.ai", ".grok.com", "grok.com", ".grokipedia.com", "grokipedia.com")
        
        while time.time() < deadline:
            try:
                all_cookies = self.page.cookies(all_info=True, all_domains=True)
                for ck in all_cookies:
                    name = ck.get("name", "").strip().lower()
                    value = ck.get("value")
                    domain = str(ck.get("domain", "") or "")
                    
                    if name != "sso" or not value:
                        continue
                    if value in existing_sso:
                        continue
                    if domain and not any(d in domain for d in accepted_domains):
                        continue
                    
                    self.log(f"✅ 成功捕获 SSO Cookie (来自: {domain or 'N/A'})")
                    return value
                
                # 检查是否有 Turnstile 需要处理
                ts_state = self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
return c ? (c.value ? 'ready' : 'pending') : 'not-found'
                """)
                
                if ts_state == "pending":
                    self.log("🔧 检测到后置 Turnstile，正在处理...")
                    token = TurnstilePatcher.solve_turnstile(self.page)
                    if token:
                        self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
c.value = arguments[0];
                        """, token)
                
                # 检查错误页面
                body_text = self.page.html.lower()
                if "access denied" in body_text and ("cloudflare" in body_text or "1020" in body_text):
                    raise Exception("访问被拒绝 - IP 被封锁")
                
                if "too many requests" in body_text or "rate limited" in body_text:
                    raise Exception("触发频率限制 (429)")
                
            except Exception as e:
                if "access denied" in str(e) or "rate limited" in str(e):
                    raise
                self.log(f"⚠️ Cookie 检查异常: {e}")
            
            time.sleep(3)  # COOKIE_POLL_INTERVAL_SECONDS
        
        self.log("❌ SSO Cookie 获取超时")
        return None
    
    def register_complete_flow(self, email: str, code_getter_func) -> Optional[Dict[str, Any]]:
        """完整注册流程"""
        self.log("🚀 开始完整注册流程...")
        
        try:
            # 1. 打开注册页面
            if not self.open_signup_page():
                raise Exception("无法打开注册页面")
            
            # 2. 填写邮箱并提交
            if not self.fill_email_and_submit(email):
                raise Exception("邮箱提交失败")
            
            # 3. 等待并填写验证码
            self.log("⏳ 等待验证码...")
            code = code_getter_func(email)
            if not code:
                raise Exception("获取验证码失败")
            
            if not self.fill_code_and_submit(code):
                raise Exception("验证码填写失败")
            
            # 4. 填写个人资料
            profile = self.fill_profile_and_submit()
            if not profile:
                raise Exception("个人资料填写失败")
            
            # 5. 等待 SSO Cookie
            sso_token = self.wait_for_sso_cookie()
            if not sso_token:
                raise Exception("SSO Cookie 获取失败")
            
            # 成功
            result = {
                "email": email,
                "sso_token": sso_token,
                "profile": profile,
                "success": True
            }
            
            self.log("🎉 注册流程完成！")
            return result
            
        except Exception as e:
            self.log(f"❌ 注册流程失败: {e}")
            return {"success": False, "error": str(e)}

# 便捷函数
def create_grok_visual_register(
    proxy: Optional[str] = None,
    headless: bool = False,
    debug_port: Optional[int] = None,
    log_fn=print
) -> GrokVisualRegisterOptimized:
    """创建 Grok 可视化注册器"""
    config = RegistrationConfig(
        proxy=proxy,
        headless=headless,
        debug_port=debug_port
    )
    return GrokVisualRegisterOptimized(config, log_fn)
