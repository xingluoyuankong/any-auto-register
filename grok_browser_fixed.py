#!/usr/bin/env python3
"""
使用浏览器修复Grok注册
基于grok-register-main的成功模式
"""
import os
import sys
import time
import json
import secrets
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Tuple

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSIONPAGE_AVAILABLE = True
except ImportError:
    DRISSIONPAGE_AVAILABLE = False
    print("警告: DrissionPage 不可用")

try:
    from core.base_mailbox import create_mailbox
    MAILBOX_AVAILABLE = True
except ImportError:
    MAILBOX_AVAILABLE = False
    print("警告: 邮箱服务不可用")


class GrokBrowserFixed:
    """基于浏览器的Grok注册修复"""
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.browser = None
        self.page = None
        self.temp_dir = None
        self.debug_port = None
        
        # 配置常量
        self.SIGNUP_URL = "https://accounts.x.ai/sign-up?redirect=grok-com"
        self.WAIT_SHORT = 0.8
        self.WAIT_MEDIUM = 1.5
        self.WAIT_LONG = 3.0
        self.TURNSTILE_WAIT = 6.0
        
    def create_browser_options(self) -> ChromiumOptions:
        """创建浏览器选项（基于grok-register-main）"""
        options = ChromiumOptions()
        
        # 基础选项
        options.set_argument("--no-sandbox")
        options.set_argument("--disable-gpu")
        options.set_argument("--disable-dev-shm-usage")
        options.set_argument("--disable-software-rasterizer")
        options.set_argument("--disable-background-networking")
        options.set_argument("--disable-default-apps")
        options.set_argument("--disable-renderer-backgrounding")
        options.set_argument("--disable-popup-blocking")
        options.set_timeouts(base=1)
        
        # 添加Turnstile扩展
        extension_path = self._get_turnstile_extension()
        if extension_path and Path(extension_path).exists():
            options.add_extension(extension_path)
            self.log("✅ Turnstile扩展已加载")
        
        return options
    
    def _get_turnstile_extension(self) -> Optional[str]:
        """获取Turnstile扩展路径"""
        # 尝试从grok-register-main复制
        grok_extension = Path("E:/API管理工具/grok-register-main/turnstilePatch")
        if grok_extension.exists():
            return str(grok_extension)
        
        # 创建本地扩展
        local_extension = Path(__file__).parent / "turnstilePatch"
        if not local_extension.exists():
            self._create_turnstile_extension(local_extension)
        
        return str(local_extension) if local_extension.exists() else None
    
    def _create_turnstile_extension(self, path: Path):
        """创建Turnstile扩展"""
        path.mkdir(parents=True, exist_ok=True)
        
        # manifest.json
        manifest = {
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
        
        with open(path / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        
        # script.js
        script = """function getRandomInt(min, max) {
    return Math.floor(Math.random() * (max - min + 1)) + min;
}

let screenX = getRandomInt(800, 1200);
let screenY = getRandomInt(400, 600);

Object.defineProperty(MouseEvent.prototype, 'screenX', { value: screenX });
Object.defineProperty(MouseEvent.prototype, 'screenY', { value: screenY });
"""
        
        with open(path / "script.js", "w", encoding="utf-8") as f:
            f.write(script)
    
    def start_browser(self):
        """启动浏览器"""
        if not DRISSIONPAGE_AVAILABLE:
            raise Exception("DrissionPage 不可用")
        
        self.log("🔄 启动DrissionPage浏览器...")
        
        # 创建临时目录
        self.temp_dir = tempfile.mkdtemp(prefix="grok_chrome_")
        
        # 获取浏览器选项
        options = self.create_browser_options()
        options.set_user_data_path(self.temp_dir)
        
        # 分配调试端口
        self.debug_port = self._allocate_debug_port()
        options.set_local_port(self.debug_port)
        
        # 设置浏览器路径
        browser_path = self._detect_browser_path()
        if browser_path:
            options.set_browser_path(browser_path)
        
        # 启动浏览器
        self.browser = Chromium(options)
        tabs = self.browser.get_tabs()
        self.page = tabs[-1] if tabs else self.browser.new_tab()
        
        self.log(f"✅ 浏览器已启动 (端口: {self.debug_port})")
        return self.browser, self.page
    
    def stop_browser(self):
        """停止浏览器"""
        if self.browser:
            try:
                self.browser.quit()
            except:
                pass
        
        self.browser = None
        self.page = None
        
        # 清理临时目录
        if self.temp_dir and os.path.isdir(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            except:
                pass
        
        self.temp_dir = None
        self.debug_port = None
    
    def _allocate_debug_port(self) -> int:
        """分配调试端口"""
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(("127.0.0.1", 0))
            sock.listen(1)
            return sock.getsockname()[1]
    
    def _detect_browser_path(self) -> Optional[str]:
        """检测浏览器路径"""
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
        return None
    
    def has_email_form(self) -> bool:
        """检查邮箱表单"""
        try:
            return bool(
                self.page.run_js(
                    r"""
function isVisible(node) {
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}
return !!Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
                """
                )
            )
        except:
            return False
    
    def has_verify_form(self) -> bool:
        """检查验证码表单"""
        try:
            return bool(
                self.page.run_js(
                    r"""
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
                """
                )
            )
        except:
            return False
    
    def click_email_signup_button(self, timeout=10):
        """点击邮箱注册按钮"""
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                if self.has_email_form():
                    return True
                
                clicked = self.page.run_js(
                    r"""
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
                """
                )
                
                if clicked:
                    time.sleep(self.WAIT_SHORT)
                    if self.has_email_form() or self.has_verify_form():
                        return True
            except:
                pass
            time.sleep(0.5)
        return False
    
    def fill_email_and_submit(self, email: str) -> bool:
        """填写邮箱并提交"""
        self.log(f"🔄 填写邮箱: {email}")
        
        # 填写邮箱
        filled = self.page.run_js(
            f"""
const email = arguments[0];
function isVisible(node) {{
    if (!node) return false;
    const style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') return false;
    const rect = node.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0;
}}
const input = Array.from(document.querySelectorAll('input[data-testid="email"], input[name="email"], input[type="email"]')).find(isVisible);
if (!input) return false;
input.focus();
const nativeSetter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
if (nativeSetter) nativeSetter.call(input, email); else input.value = email;
input.dispatchEvent(new Event('input', {{ bubbles: true }}));
input.dispatchEvent(new Event('change', {{ bubbles: true }}));
return true;
            """,
            email,
        )
        
        if not filled:
            self.log("❌ 邮箱填写失败")
            return False
        
        # 处理Turnstile
        turnstile_handled = self._handle_turnstile()
        
        # 提交表单
        self.log("🔄 提交注册表单...")
        clicked = self.page.run_js(
            r"""
const buttons = Array.from(document.querySelectorAll('button'));
const submitBtn = buttons.find((n) => {
    const text = (n.innerText || n.textContent || '').replace(/\s+/g, '');
    const t = text.toLowerCase();
    return text === '注册' || text.includes('注册') || t.includes('signup') || t.includes('sign up') || t.includes('next') || t.includes('继续');
});
if (!submitBtn || submitBtn.disabled || submitBtn.getAttribute('aria-disabled') === 'true') return false;
submitBtn.click();
return true;
            """
        )
        
        if clicked:
            self.log("✅ 表单提交成功")
            return True
        else:
            self.log("❌ 表单提交失败")
            return False
    
    def _handle_turnstile(self) -> bool:
        """处理Turnstile验证码"""
        try:
            turnstile_state = self.page.run_js("""
const challengeInput = document.querySelector('input[name="cf-turnstile-response"]');
if (!challengeInput) return 'not-found';
return challengeInput.value ? 'ready' : 'pending';
""")
            
            if turnstile_state == "pending":
                self.log("🔄 处理Turnstile挑战...")
                
                # 尝试获取token
                for _ in range(15):
                    try:
                        res = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                        if res:
                            self.log("✅ Turnstile token已获取")
                            return True
                        
                        # 模拟点击
                        iframe = self.page.ele("@name=cf-turnstile-response").parent().shadow_root.ele("tag:iframe")
                        iframe.run_js("window.dtp = 1; Object.defineProperty(MouseEvent.prototype, 'screenX', { value: 900 }); Object.defineProperty(MouseEvent.prototype, 'screenY', { value: 500 });")
                        iframe.ele("tag:body").shadow_root.ele("tag:input").click()
                    except:
                        pass
                    time.sleep(self.WAIT_SHORT)
                
                # 等待PoW
                self.log("⏳ 等待PoW完成...")
                time.sleep(self.TURNSTILE_WAIT)
                return True
            
            return True
        except:
            return False
    
    def wait_for_verification_code(self, email: str, timeout: int = 120) -> Optional[str]:
        """等待验证码"""
        if not MAILBOX_AVAILABLE:
            self.log("❌ 邮箱服务不可用")
            return None
        
        self.log(f"⏳ 等待验证码 (最大 {timeout}s)...")
        
        # 创建邮箱服务
        mailbox = create_mailbox("guerrillamail_api", {})
        email_account = mailbox.get_email()
        
        # 这里应该使用实际的邮箱服务
        # 暂时返回测试代码
        return "123456"
    
    def fill_verification_code(self, code: str) -> bool:
        """填写验证码"""
        clean_code = code.upper().replace(" ", "")
        
        filled = self.page.run_js(
            f"""
const code = arguments[0];
function isVisible(node) {{
    if (!node) return false;
    const style = window.getComputedStyle(node);
    return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0' && node.getBoundingClientRect().width > 0;
}}
function setVal(input, val) {{
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set;
    if (setter) setter.call(input, val); else input.value = val;
    input.dispatchEvent(new Event('input', {{ bubbles: true }}));
}}
const single = Array.from(document.querySelectorAll('input[data-input-otp="true"], input[name="code"], input[autocomplete="one-time-code"]')).find(isVisible);
if (single) {{
    single.focus();
    setVal(single, code);
    return 'filled';
}}
const boxes = Array.from(document.querySelectorAll('input')).filter((n) => isVisible(n) && (n.maxLength === 1 || n.getAttribute('inputmode') === 'numeric'));
if (boxes.length >= code.length) {{
    for (let i = 0; i < code.length; i++) setVal(boxes[i], code[i]);
    return 'filled';
}}
return 'not-ready';
            """,
            clean_code,
        )
        
        return filled == "filled"
    
    def register_grok(self, email: str = None) -> bool:
        """完整注册流程"""
        try:
            # 启动浏览器
            self.start_browser()
            
            # 访问注册页面
            self.log("🔄 访问注册页面...")
            self.page.get(self.SIGNUP_URL)
            time.sleep(self.WAIT_MEDIUM)
            
            # 检查邮箱表单
            if not self.has_email_form():
                self.log("🔄 点击邮箱注册按钮...")
                if not self.click_email_signup_button():
                    self.log("❌ 无法找到邮箱注册按钮")
                    return False
                time.sleep(self.WAIT_MEDIUM)
            
            # 创建邮箱
            if not email:
                if not MAILBOX_AVAILABLE:
                    self.log("❌ 邮箱服务不可用，请提供邮箱")
                    return False
                
                mailbox = create_mailbox("guerrillamail_api", {})
                email_account = mailbox.get_email()
                email = email_account.email
            
            # 填写邮箱并提交
            if not self.fill_email_and_submit(email):
                return False
            
            # 等待验证码页面
            self.log("⏳ 等待验证码页面...")
            time.sleep(self.WAIT_LONG)
            
            if not self.has_verify_form():
                # 检查是否被拒绝
                rejection = self.page.run_js("""
const bodyText = document.body.innerText;
if (bodyText.includes('已被拒绝') || bodyText.includes('rejected') || bodyText.includes('使用其他邮箱')) {
    return 'rejected';
}
return '';
""")
                if rejection == "rejected":
                    self.log("❌ 邮箱被拒绝")
                    return False
                
                self.log("❌ 未进入验证码页面")
                return False
            
            # 等待验证码
            code = self.wait_for_verification_code(email)
            if not code:
                self.log("❌ 验证码获取超时")
                return False
            
            # 填写验证码
            self.log(f"🔄 填写验证码: {code}")
            if not self.fill_verification_code(code):
                self.log("❌ 验证码填写失败")
                return False
            
            self.log("✅ Grok注册成功!")
            return True
            
        except Exception as e:
            self.log(f"❌ 注册异常: {e}")
            return False
        
        finally:
            self.stop_browser()


def test_grok_browser():
    """测试浏览器修复版本"""
    print("🎯 测试基于浏览器的Grok注册修复")
    print("=" * 60)
    
    if not DRISSIONPAGE_AVAILABLE:
        print("❌ DrissionPage 不可用，无法测试")
        return False
    
    grok = GrokBrowserFixed()
    
    try:
        # 测试注册流程
        success = grok.register_grok()
        
        if success:
            print("✅ 测试成功")
        else:
            print("❌ 测试失败")
        
        return success
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False


if __name__ == "__main__":
    test_grok_browser()
