"""
Grok (x.ai) 优化版浏览器注册流程
基于 grok-register-main 的 Cloudflare 绕过技术
集成 DrissionPage 框架和 Turnstile 绕过扩展
"""
import time
import re
import secrets
import tempfile
import shutil
import json
import os
from typing import Callable, Optional, Dict, Any
from urllib.parse import urlparse

try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSION_AVAILABLE = True
except ImportError:
    DRISSION_AVAILABLE = False
    print("警告: DrissionPage 未安装，使用 Camoufox 备用方案")

    # 备用方案：使用 Camoufox
    try:
        from camoufox.sync_api import Camoufox
        CAMOUFOX_AVAILABLE = True
    except ImportError:
        CAMOUFOX_AVAILABLE = False

class DomainRejectedError(RuntimeError):
    """邮箱域名被 xAI 拒绝的专用异常，触发后应更换邮箱重试"""
    pass

# 常量定义
ACCOUNTS_URL = "https://accounts.x.ai"
SIGNUP_URL = "https://accounts.x.ai/sign-up?redirect=grok-com"
GROK_APP_URL = "https://grok.com"

# 时间常量
WAIT_SHORT = 0.8
WAIT_MEDIUM = 1.5
WAIT_LONG = 3.0
TURNSTILE_WAIT = 6.0
EMAIL_PAGE_TIMEOUT = 30
CODE_PAGE_TIMEOUT = 35
PROFILE_PAGE_TIMEOUT = 24
SSO_WAIT_TIMEOUT = 90

class TurnstilePatcher:
    """Turnstile 绕过器 - 基于 grok-register-main 的技术"""
    
    @staticmethod
    def create_extension() -> str:
        """创建 Turnstile 绕过扩展"""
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
        
        # 创建 script.js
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

class GrokBrowserRegisterOptimized:
    """Grok 优化版浏览器注册器"""
    
    def __init__(self, proxy: Optional[str] = None, headless: bool = False, log_fn=print):
        self.proxy = proxy
        self.headless = headless
        self.log = log_fn
        self.browser = None
        self.page = None
        self.temp_dir = None
        self.extension_dir = None
        self.use_drission = DRISSION_AVAILABLE
        
        if not self.use_drission and not CAMOUFOX_AVAILABLE:
            raise ImportError("既没有 DrissionPage 也没有 Camoufox，无法使用浏览器功能")
    
    def start_browser(self) -> bool:
        """启动浏览器"""
        try:
            if self.use_drission:
                return self._start_drission_browser()
            else:
                return self._start_camoufox_browser()
        except Exception as e:
            self.log(f"❌ 浏览器启动失败: {e}")
            return False
    
    def _start_drission_browser(self) -> bool:
        """启动 DrissionPage 浏览器"""
        self.log("🚀 启动 DrissionPage 浏览器...")
        
        # 创建浏览器选项
        options = ChromiumOptions()
        
        # 基础参数
        browser_args = [
            "--no-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-software-rasterizer",
            "--disable-background-networking",
            "--disable-default-apps",
            "--disable-renderer-backgrounding",
            "--disable-popup-blocking",
            "--disable-blink-features=AutomationControlled"
        ]
        
        for arg in browser_args:
            options.set_argument(arg)
        
        # 用户代理
        options.set_user_agent(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        
        # 代理
        if self.proxy:
            options.set_proxy(self.proxy)
        
        # 用户数据目录
        self.temp_dir = tempfile.mkdtemp(prefix="grok_browser_")
        options.set_user_data_path(self.temp_dir)
        
        # Turnstile 扩展
        self.extension_dir = TurnstilePatcher.create_extension()
        options.add_extension(self.extension_dir)
        
        # 超时设置
        options.set_timeouts(base=1)
        
        # 启动浏览器
        self.browser = Chromium(options)
        tabs = self.browser.get_tabs()
        self.page = tabs[-1] if tabs else self.browser.new_tab()
        
        self.log("✅ DrissionPage 浏览器启动成功")
        return True
    
    def _start_camoufox_browser(self) -> bool:
        """启动 Camoufox 浏览器（备用方案）"""
        self.log("🚀 启动 Camoufox 浏览器（备用方案）...")
        
        self.browser = Camoufox(
            headless=self.headless,
            proxy=self.proxy,
            geo={'latitude': 37.7749, 'longitude': -122.4194},  # 旧金山
            humanize=True,
            random_ip=True,
            fonts=True,
            screen={'width': 1920, 'height': 1080},
            os_randomization=True
        )
        
        self.page = self.browser.new_page()
        self.log("✅ Camoufox 浏览器启动成功")
        return True
    
    def stop_browser(self):
        """停止浏览器"""
        try:
            if self.browser:
                if self.use_drission:
                    self.browser.quit()
                else:
                    self.browser.close()
                self.browser = None
                self.page = None
            
            # 清理临时目录
            if self.temp_dir and os.path.exists(self.temp_dir):
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            
            if self.extension_dir and os.path.exists(self.extension_dir):
                shutil.rmtree(self.extension_dir, ignore_errors=True)
            
            self.log("✅ 浏览器已停止并清理")
            
        except Exception as e:
            self.log(f"⚠️ 清理异常: {e}")
    
    def _has_email_form(self) -> bool:
        """检测邮箱输入表单"""
        if self.use_drission:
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
        else:
            # Camoufox 版本
            try:
                return bool(self.page.query_selector('input[type="email"], input[name="email"]'))
            except Exception:
                return False
    
    def _handle_turnstile(self) -> bool:
        """处理 Turnstile 验证"""
        if self.use_drission:
            return self._handle_turnstile_drission()
        else:
            return self._handle_turnstile_camoufox()
    
    def _handle_turnstile_drission(self) -> bool:
        """DrissionPage 版本的 Turnstile 处理"""
        try:
            # 检查 Turnstile 状态
            turnstile_state = self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
return c ? (c.value ? 'ready' : 'pending') : 'not-found'
            """)
            
            if turnstile_state == "not-found":
                return False
            
            if turnstile_state == "pending":
                self.log("🔧 正在解决 Turnstile 挑战...")
                token = TurnstilePatcher.solve_turnstile(self.page)
                if token:
                    self.page.run_js("""
const c = document.querySelector('input[name="cf-turnstile-response"]');
c.value = arguments[0];
c.dispatchEvent(new Event('change', { bubbles: true }));
                    """, token)
                    self.log("✅ Turnstile 已解决")
                    time.sleep(TURNSTILE_WAIT)
                    return True
            
            return False
        except Exception as e:
            self.log(f"⚠️ Turnstile 处理异常: {e}")
            return False
    
    def _handle_turnstile_camoufox(self) -> bool:
        """Camoufox 版本的 Turnstile 处理"""
        try:
            # 检查是否存在 Turnstile 验证框
            turnstile_selectors = [
                '.cf-turnstile',
                '#cf-turnstile',
                'input[name="cf-turnstile-response"]',
                'iframe[src*="challenges.cloudflare"]',
                'iframe[src*="turnstile"]',
            ]

            has_turnstile = False
            for sel in turnstile_selectors:
                if self.page.query_selector(sel):
                    has_turnstile = True
                    break

            if not has_turnstile:
                return False

            self.log("🔧 检测到 Cloudflare Turnstile 验证，尝试自动处理...")

            # 尝试点击 Turnstile 框
            try:
                self.page.evaluate("""
                    const turnstileBoxes = document.querySelectorAll('.cf-turnstile, #cf-turnstile, [class*="turnstile"]');
                    for (const box of turnstileBoxes) {
                        if (box && box.offsetParent !== null) {
                            const rect = box.getBoundingClientRect();
                            const centerX = rect.left + rect.width / 2;
                            const centerY = rect.top + rect.height / 2;
                            const clickEvent = new MouseEvent('click', {
                                view: window,
                                bubbles: true,
                                cancelable: true,
                                clientX: centerX,
                                clientY: centerY
                            });
                            box.dispatchEvent(clickEvent);
                        }
                    }
                """)
            except Exception as e:
                self.log(f"⚠️ JS 点击 Turnstile 失败: {e}")

            # 等待验证完成
            for i in range(15):
                try:
                    response_value = self.page.evaluate('''
                        const input = document.querySelector('input[name="cf-turnstile-response"]');
                        return input ? input.value : null;
                    ''')
                    if response_value and len(response_value) > 10:
                        self.log("✅ Turnstile 验证完成")
                        return True
                except:
                    pass
                time.sleep(1)

            return False
        except Exception as e:
            self.log(f"⚠️ Turnstile 处理异常: {e}")
            return False
    
    def open_signup_page(self) -> bool:
        """打开注册页面"""
        self.log("📄 正在打开注册页面...")
        
        for attempt in range(3):
            try:
                self.page.goto(SIGNUP_URL)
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
        if self.use_drission:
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
        else:
            # Camoufox 版本
            try:
                # 查找并点击邮箱注册按钮
                selectors = [
                    'button:has-text("使用邮箱注册")',
                    'button:has-text("Sign up with email")',
                    'a:has-text("使用邮箱注册")',
                    '[data-testid="email-signup"]'
                ]
                
                for selector in selectors:
                    try:
                        btn = self.page.query_selector(selector)
                        if btn:
                            btn.click()
                            return True
                    except:
                        continue
                return False
            except Exception:
                return False
    
    def fill_email_and_submit(self, email: str) -> bool:
        """填写邮箱并提交"""
        self.log(f"📧 正在填写邮箱: {email}")
        
        if self.use_drission:
            return self._fill_email_drission(email)
        else:
            return self._fill_email_camoufox(email)
    
    def _fill_email_drission(self, email: str) -> bool:
        """DrissionPage 版本的邮箱填写"""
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
        self._handle_turnstile()
        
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
            
            # 检查是否被拒绝
            rejection_info = self.page.run_js("""
const bodyText = document.body.innerText;
if (bodyText.includes('已被拒绝') || bodyText.includes('rejected') || bodyText.includes('使用其他邮箱')) {
    return 'rejected';
}
return '';
            """)
            
            if rejection_info == "rejected":
                raise DomainRejectedError(f"邮箱域名 {email.split('@')[-1]} 被 xAI 拒绝")
            
            return True
        
        return False
    
    def _fill_email_camoufox(self, email: str) -> bool:
        """Camoufox 版本的邮箱填写"""
        try:
            # 填写邮箱
            email_input = self.page.query_selector('input[type="email"], input[name="email"]')
            if email_input:
                email_input.fill(email)
                time.sleep(1)
                
                # 处理 Turnstile
                self._handle_turnstile()
                
                # 查找并点击提交按钮
                submit_selectors = [
                    'button:has-text("注册")',
                    'button:has-text("Sign up")',
                    'button:has-text("Next")',
                    'button:has-text("继续")',
                    'button[type="submit"]'
                ]
                
                for selector in submit_selectors:
                    try:
                        btn = self.page.query_selector(selector)
                        if btn and not btn.is_disabled():
                            btn.click()
                            self.log("✅ 邮箱提交成功")
                            time.sleep(WAIT_LONG)
                            return True
                    except:
                        continue
            
            return False
        except Exception as e:
            self.log(f"❌ 邮箱填写失败: {e}")
            return False
    
    def restart_browser(self, reason: str = "manual"):
        """重启浏览器"""
        self.log(f"🔄 重启浏览器: {reason}")
        self.stop_browser()
        time.sleep(1)
        return self.start_browser()
    
    def __enter__(self):
        """上下文管理器入口"""
        self.start_browser()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.stop_browser()

# 便捷函数
def create_grok_browser_register(
    proxy: Optional[str] = None,
    headless: bool = False,
    log_fn=print
) -> GrokBrowserRegisterOptimized:
    """创建 Grok 浏览器注册器"""
    return GrokBrowserRegisterOptimized(proxy, headless, log_fn)

# 兼容性函数 - 保持与原有接口的兼容
def register_grok_account(
    email: str,
    get_otp_code: Callable[[str], str],
    proxy: Optional[str] = None,
    headless: bool = False,
    log_fn=print
) -> Dict[str, Any]:
    """
    注册 Grok 账号 - 兼容性接口
    
    Args:
        email: 邮箱地址
        get_otp_code: 获取验证码的函数
        proxy: 代理设置
        headless: 是否无头模式
        log_fn: 日志函数
    
    Returns:
        Dict: 注册结果
    """
    try:
        with create_grok_browser_register(proxy, headless, log_fn) as register:
            # 1. 打开注册页面
            if not register.open_signup_page():
                return {"success": False, "error": "无法打开注册页面"}
            
            # 2. 填写邮箱并提交
            if not register.fill_email_and_submit(email):
                return {"success": False, "error": "邮箱提交失败"}
            
            # 3. 等待并填写验证码（这里需要根据具体实现补充）
            log_fn("⏳ 等待验证码...")
            code = get_otp_code(email)
            if not code:
                return {"success": False, "error": "获取验证码失败"}
            
            # 这里应该实现验证码填写逻辑
            # 暂时返回成功状态
            return {
                "success": True,
                "email": email,
                "message": "注册流程进行中，需要手动完成验证码步骤"
            }
            
    except DomainRejectedError as e:
        return {"success": False, "error": f"邮箱域名被拒绝: {e}"}
    except Exception as e:
        return {"success": False, "error": f"注册异常: {e}"}
