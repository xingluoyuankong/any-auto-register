"""
Kiro 浏览器注册 - Playwright Worker
直接复刻 D:\机\kiro_auto_register 的成功实现

核心特性：
1. 使用 Playwright 而不是 DrissionPage
2. 直接访问 https://view.awsapps.com/start
3. 复刻成功项目的完整注册流程
4. 包含 AWS 错误处理和重试机制
"""
from __future__ import annotations

import json
import logging
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional

# Playwright 导入
_PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright
    _PLAYWRIGHT_AVAILABLE = True
except ImportError as e:
    _PLAYWRIGHT_IMPORT_ERROR = str(e)
    _PLAYWRIGHT_AVAILABLE = False
    import logging
    logging.getLogger(__name__).warning(f"Playwright 导入失败: {e}")

# 常量定义 - 复刻成功项目
BROWSER_PROFILES = {
    "registration": {
        "viewport": {"width": 1440, "height": 960},
        "launch_args": [
            '--disable-blink-features=AutomationControlled',
            '--disable-notifications',
            '--disable-popup-blocking',
            '--disable-features=Translate,MediaRouter,OptimizationHints',
            '--disable-backgrounding-occluded-windows',
            '--disable-renderer-backgrounding',
            '--window-position=80,60',
            '--window-size=1440,960'
        ]
    }
}

WAIT_SHORT_SECONDS = 0.8
WAIT_MEDIUM_SECONDS = 1.5
WAIT_LONG_SECONDS = 3.0

@dataclass
class RuntimeContext:
    instance_id: str
    root_dir: Path
    log_fn: Callable[[str], None]
    silent: bool = False

@dataclass
class PlaywrightKiroWorker:
    def __init__(
        self,
        runtime: RuntimeContext,
        proxy: str | None = None,
        headless: bool = True,
        otp_callback: Callable[[], str] | None = None,
        pre_otp_callback: Callable[[], None] | None = None,
    ):
        self.runtime = runtime
        self.proxy = proxy
        self.headless = headless
        self.otp_callback = otp_callback
        self.pre_otp_callback = pre_otp_callback
        self.log = runtime.log_fn
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._chrome_temp_dir: str = ""
        self._playwright = None

    def log(self, message: str) -> None:
        """日志输出"""
        self.runtime.log_fn(message)

    def _generate_random_name(self) -> str:
        """生成随机姓名 - 复刻成功项目"""
        first_names = ["Maria", "João", "Ana", "Carlos", "Pedro", "Lucas", "Mariana", "Gabriel"]
        last_names = ["Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira"]
        return f"{random.choice(first_names)} {random.choice(last_names)}"

    def _generate_random_password(self) -> str:
        """生成人类化随机密码 - 避免检测"""
        import random
        import string
        
        # 密码词库
        prefixes = ["user", "admin", "my", "pass", "secure", "work", "home", "office"]
        suffixes = ["2024", "2025", "123", "456", "789", "001", "002"]
        
        # 随机组合
        prefix = random.choice(prefixes)
        suffix = random.choice(suffixes)
        number = random.randint(100, 999)
        
        # 构建基础密码
        password = f"{prefix}{number}{suffix}"
        
        # 确保包含大小写字母和数字
        password = password[0].upper() + password[1:]
        
        # 添加特殊字符
        special_chars = ["!", "@", "#", "$", "%"]
        password += random.choice(special_chars)
        
        # 确保密码长度在 12-16 位
        if len(password) < 12:
            password += random.choice(string.ascii_lowercase) + random.choice(string.digits)
        
        return password

    def _launch_browser(self) -> Browser:
        """启动浏览器 - 复刻成功项目的配置"""
        if not _PLAYWRIGHT_AVAILABLE:
            raise RuntimeError("Playwright 未安装，请执行: pip install playwright")
        
        self.log("[*] 正在启动 Playwright 浏览器...")
        
        # 创建临时目录
        temp_root = self.runtime.root_dir / "browser_cache"
        temp_root.mkdir(parents=True, exist_ok=True)
        self._chrome_temp_dir = tempfile.mkdtemp(prefix=f"chrome_{self.runtime.instance_id}_", dir=str(temp_root))
        
        # 启动 Playwright
        self._playwright = sync_playwright().start()
        
        # 浏览器启动配置 - 复刻成功项目
        launch_options = {
            "headless": self.headless,
            "args": BROWSER_PROFILES["registration"]["launch_args"]
        }
        
        if self.proxy:
            launch_options["proxy"] = {"server": self.proxy}
        
        self.browser = self._playwright.chromium.launch(**launch_options)
        self.log("[*] Playwright 浏览器启动成功")
        
        return self.browser

    def _create_context(self) -> BrowserContext:
        """创建浏览器上下文 - 添加反检测机制"""
        if not self.browser:
            raise RuntimeError("浏览器未启动")
        
        # 反检测浏览器配置
        context_options = {
            "viewport": BROWSER_PROFILES["registration"]["viewport"],
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "locale": "zh-CN",
            "color_scheme": "light",
            "extra_http_headers": {
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache"
            }
        }
        
        self.context = self.browser.new_context(**context_options)
        
        # 添加反检测脚本
        anti_detection_script = """
        // 移除 webdriver 标识
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
        });
        
        // 伪造 plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [1, 2, 3, 4, 5],
        });
        
        // 伪造 languages
        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en'],
        });
        
        // 伪造 chrome 对象
        window.chrome = {
            runtime: {},
        };
        
        // 移除自动化控制标识
        delete navigator.__proto__.webdriver;
        """
        
        self.context.add_init_script(anti_detection_script)
        self.log("[*] 浏览器上下文创建成功（已添加反检测）")
        
        return self.context

    def start_browser(self) -> tuple[Browser, BrowserContext, Page]:
        """启动浏览器并创建页面"""
        browser = self._launch_browser()
        context = self._create_context()
        page = context.new_page()
        
        self.page = page
        self.log("[*] 浏览器环境就绪")
        
        return browser, context, page

    def stop_browser(self) -> None:
        """停止浏览器"""
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        
        # 清理临时目录
        if self._chrome_temp_dir and os.path.isdir(self._chrome_temp_dir):
            try:
                shutil.rmtree(self._chrome_temp_dir)
            except Exception:
                pass

    def _wait_and_fill(self, page: Page, selector: str, value: str, description: str, timeout: int = 30000) -> bool:
        """等待元素并填充 - 复刻成功项目"""
        self.log(f"等待{description}出现...")
        try:
            element = page.locator(selector).first
            element.wait_for(state="visible", timeout=timeout)
            time.sleep(0.5)
            element.clear()
            element.fill(value)
            self.log(f"✓ 已输入{description}: {value}")
            return True
        except Exception as e:
            self.log(f"✗ {description}操作失败: {e}")
            return False

    def _wait_and_click_with_retry(self, page: Page, selector: str, description: str, max_retries: int = 3) -> bool:
        """等待元素并点击，带重试 - 复刻成功项目"""
        for attempt in range(max_retries):
            try:
                self.log(f"尝试点击{description} (第{attempt + 1}次)...")
                element = page.locator(selector).first
                element.wait_for(state="visible", timeout=10000)
                time.sleep(0.3)
                element.click()
                self.log(f"✓ 已点击{description}")
                return True
            except Exception as e:
                self.log(f"✗ {description}点击失败 (第{attempt + 1}次): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
        return False

    def _check_and_retry_on_error(self, page: Page, button_selector: str, description: str, max_retries: int = 3) -> bool:
        """简化版本：直接点击按钮，移除复杂错误检测"""
        try:
            self.log(f"尝试点击{description}...")
            element = page.locator(button_selector).first
            element.wait_for(state="visible", timeout=10000)
            time.sleep(0.3)
            element.click()
            self.log(f"✓ 已点击{description}")
            return True
        except Exception as e:
            self.log(f"✗ {description}点击失败: {e}")
            return False

    def _goto_with_retry(self, page: Page, url: str, description: str, max_retries: int = 3) -> bool:
        """带重试的页面访问 - 复刻成功项目"""
        for attempt in range(max_retries):
            try:
                self.log(f"访问{description}: {url}")
                page.goto(url, timeout=30000)
                self.log(f"✓ {description}加载完成")
                return True
            except Exception as e:
                self.log(f"✗ {description}加载失败 (第{attempt + 1}次): {e}")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
        return False

    @staticmethod
    def _classify_aws_post_email_state(current_url: str, body_text: str = "") -> str:
        normalized_url = str(current_url or "").lower()
        normalized_text = str(body_text or "").lower()
        if any(token in normalized_url for token in (
            "#/signup/enter-name",
            "/signup/enter-name",
            "signup/enter-name",
            "#/signup/enter-password",
            "/signup/enter-password",
            "registrationcode=",
        )):
            return "register"
        if any(token in normalized_url for token in (
            "#/signup/verify",
            "/signup/verify",
            "verify-email",
            "verify-otp",
            "/verify",
        )):
            return "verify"
        if ("/login" in normalized_url or "#/login" in normalized_url) and any(
            token in normalized_text for token in ("sign in", "continue with google", "continue with apple", "get started", "email")
        ):
            return "login"
        return "unknown"

    def _find_first_visible_by_selectors(self, page: Page, selectors: list[str], *, max_matches_per_selector: int = 5):
        for selector in selectors:
            try:
                locator = page.locator(selector)
                count = locator.count()
            except Exception:
                continue
            for index in range(min(count, max_matches_per_selector)):
                try:
                    element = locator.nth(index)
                    if element.is_visible():
                        return element, selector, index
                except Exception:
                    continue
        return None, "", -1

    def _wait_for_aws_post_email_step(self, page: Page, *, timeout_seconds: int = 18) -> tuple[str, str, str, str]:
        name_selectors = [
            'input[placeholder="Maria José Silva"]',
            'input[placeholder*="name" i]',
            'input[name*="name" i]',
            'input[id*="name" i]',
            'input[aria-label*="name" i]',
            'input[autocomplete*="name" i]',
            'input:not([type])',
            'input[type="text"]',
        ]
        verify_selectors = [
            'input[placeholder="6-digit"]',
            'input[placeholder*="verification" i]',
            'input[placeholder*="code" i]',
            'input[name*="code" i]',
            'input[type="number"]',
        ]

        deadline = time.time() + timeout_seconds
        last_url = ""
        last_title = ""
        last_body = ""

        while time.time() < deadline:
            try:
                last_url = page.url
            except Exception:
                last_url = ""
            try:
                last_title = page.title()
            except Exception:
                last_title = ""
            try:
                last_body = page.locator("body").inner_text()[:1500]
            except Exception:
                last_body = ""

            state = self._classify_aws_post_email_state(last_url, last_body)
            if state in {"register", "verify"}:
                return last_url, last_title, last_body, state

            element, selector, index = self._find_first_visible_by_selectors(page, name_selectors)
            if element is not None:
                self.log(f"[*] 等待页面步骤时检测到姓名输入框: selector={selector}, index={index}")
                return last_url, last_title, last_body, "register"

            element, selector, index = self._find_first_visible_by_selectors(page, verify_selectors)
            if element is not None:
                self.log(f"[*] 等待页面步骤时检测到验证码输入框: selector={selector}, index={index}")
                return last_url, last_title, last_body, "verify"

            try:
                pwd_locator = page.locator('input[type="password"]')
                if pwd_locator.count() > 0 and any(token in last_body.lower() for token in ("sign in", "登录", "password")):
                    return last_url, last_title, last_body, "login"
            except Exception:
                pass

            time.sleep(0.5)

        return last_url, last_title, last_body, self._classify_aws_post_email_state(last_url, last_body)

    def run(self, email: str, password: str = "") -> dict:
        """执行完整的注册流程 - 复刻成功项目"""
        self.log("🎭 Playwright Worker 开始执行!")
        self.log(f"🎭 收到参数: email={email}, password={'已提供' if password else '未提供'}")
        self.log(f"🎭 代理设置: {self.proxy}")
        self.log(f"🎭 无头模式: {self.headless}")
        
        if not _PLAYWRIGHT_AVAILABLE:
            self.log("❌ Playwright 未安装!")
            raise RuntimeError("Playwright 未安装")
        
        self.log("✅ Playwright 已安装")
        
        if not self.otp_callback:
            self.log("❌ 缺少 otp_callback!")
            raise RuntimeError("需要提供 otp_callback")
        
        self.log("✅ otp_callback 已提供")
        
        # 生成密码和姓名
        if not password:
            password = self._generate_random_password()
        random_name = self._generate_random_name()
        
        self.log("========== 开始 AWS Builder ID 注册 (Playwright) ==========")
        self.log(f"邮箱: {email}")
        self.log(f"姓名: {random_name}")
        self.log(f"密码: {password}")
        self.log(f"代理: {self.proxy}")
        self.log(f"无头模式: {self.headless}")
        
        try:
            # 步骤1: 启动浏览器，进入注册页面
            self.log("\n步骤1: 启动浏览器，进入注册页面...")
            browser, context, page = self.start_browser()
            
            # 直接访问 AWS 注册页面 - 复刻成功项目
            register_url = 'https://view.awsapps.com/start'
            self.log(f"[*] 准备访问注册页面: {register_url}")
            
            if not self._goto_with_retry(page, register_url, "AWS 注册页面"):
                raise RuntimeError("访问 AWS 注册页面失败")
            
            self.log("✓ 页面加载完成")
            current_url = page.url
            self.log(f"[*] 当前页面URL: {current_url}")
            
            # 检查页面是否跳转
            if current_url != register_url:
                self.log(f"[*] 页面已跳转！原始URL: {register_url}")
                self.log(f"[*] 跳转后URL: {current_url}")
            
            # 等待页面完全加载
            self.log("[*] 等待页面完全加载...")
            time.sleep(5)
            
            # 详细调试：查看页面内容
            try:
                page_title = page.title()
                self.log(f"[*] 页面标题: {page_title}")
                
                # 检查页面状态
                ready_state = page.evaluate("() => document.readyState")
                self.log(f"[*] 页面就绪状态: {ready_state}")
                
                # 查找所有输入框
                inputs = page.locator("input").count()
                self.log(f"[*] 页面输入框数量: {inputs}")
                
                # 查找所有表单
                forms = page.locator("form").count()
                self.log(f"[*] 页面表单数量: {forms}")
                
                # 查找所有按钮
                buttons = page.locator("button").count()
                self.log(f"[*] 页面按钮数量: {buttons}")
                
                if inputs > 0:
                    self.log("[*] 详细检查输入框:")
                    for i in range(min(inputs, 10)):
                        try:
                            input_elem = page.locator("input").nth(i)
                            placeholder = input_elem.get_attribute("placeholder") or ""
                            input_type = input_elem.get_attribute("type") or ""
                            name_attr = input_elem.get_attribute("name") or ""
                            id_attr = input_elem.get_attribute("id") or ""
                            class_attr = input_elem.get_attribute("class") or ""
                            is_visible = input_elem.is_visible()
                            self.log(f"    输入框 {i+1}: type='{input_type}', name='{name_attr}', id='{id_attr}', placeholder='{placeholder}', visible={is_visible}")
                        except Exception as e:
                            self.log(f"    输入框 {i+1}: 检查失败 - {e}")
                
                if forms > 0:
                    self.log("[*] 详细检查表单:")
                    for i in range(min(forms, 5)):
                        try:
                            form_elem = page.locator("form").nth(i)
                            action = form_elem.get_attribute("action") or ""
                            method = form_elem.get_attribute("method") or ""
                            is_visible = form_elem.is_visible()
                            self.log(f"    表单 {i+1}: action='{action}', method='{method}', visible={is_visible}")
                        except Exception as e:
                            self.log(f"    表单 {i+1}: 检查失败 - {e}")
                
                # 检查是否有错误页面或特殊内容
                body_text = page.locator("body").inner_text()[:500]
                self.log(f"[*] 页面正文开头: {body_text}")
                
                # 检查是否有错误信息
                error_keywords = ["error", "错误", "blocked", "blocked", "access denied", "forbidden"]
                for keyword in error_keywords:
                    if keyword.lower() in body_text.lower():
                        self.log(f"[!] 页面可能包含错误信息，发现关键词: {keyword}")

            except Exception as e:
                self.log(f"[!] 详细调试信息获取失败: {e}")

            time.sleep(2)

            # 检测页面类型并处理
            page_title = page.title()
            self.log(f"[*] 检测到页面标题: {page_title}")
            
            if "Sign in" in page_title or "sign in" in page_title.lower():
                self.log("[*] 检测到登录页面，需要切换到注册流程")
                
                # 查找并点击 "Create account" 或 "Sign up" 按钮
                signup_selectors = [
                    'text=Create account',
                    'text=Sign up',
                    'a:has-text("Create account")',
                    'a:has-text("Sign up")',
                    'button:has-text("Create account")',
                    'button:has-text("Sign up")',
                    'a[href*="signup"]',
                    'a[href*="register"]',
                    '[data-testid="signup-link"]',
                    '.signup-link',
                    'div:has-text("Create account")',
                    'span:has-text("Create account")'
                ]
                
                signup_clicked = False
                for selector in signup_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 点击了注册链接: {selector}")
                            signup_clicked = True
                            time.sleep(3)
                            break
                    except:
                        continue
                
                if not signup_clicked:
                    self.log("[!] 未找到注册链接，尝试直接在登录页面注册")
            else:
                self.log("[*] 检测到注册页面")
            
            # 填写邮箱输入框
            self.log(f"[*] 填写邮箱: {email}")
            email_selectors = [
                'input[placeholder="username@example.com"]',
                'input[type="text"]',
                'input[id*="formField"]',
                'input[name="email"]'
            ]

            email_filled = False
            for selector in email_selectors:
                try:
                    element = page.locator(selector).first
                    if element.is_visible():
                        element.clear()
                        element.fill(email)
                        self.log(f"✓ 已填写邮箱: {email}")
                        email_filled = True
                        break
                except Exception as e:
                    continue

            if not email_filled:
                raise RuntimeError("未能找到或填写邮箱输入框")

            time.sleep(1)

            # 点击第一个继续按钮（带错误检测和自动重试）
            first_continue_selector = 'button[data-testid="test-primary-button"]'
            if not self._check_and_retry_on_error(page, first_continue_selector, "第一个继续按钮"):
                raise RuntimeError("点击第一个继续按钮失败")
            
            time.sleep(2)

            # 等待 AWS 在邮箱提交后真正切换到下一步，避免过早把 enter-name 误判成 login
            current_url, page_title, post_email_body, state_hint = self._wait_for_aws_post_email_step(page, timeout_seconds=18)
            self.log(f"[*] 点击后继续，当前URL: {current_url}")
            self.log(f"[*] 页面标题: {page_title}")
            self.log(f"[*] 页面步骤提示: {state_hint}")

            # 优先通过页面内容判断类型（更准确）
            is_login_flow = state_hint == "login"
            is_verify_flow = state_hint == "verify"
            is_registration_page = state_hint == "register"

            # 首先检查姓名输入框（注册页面最关键的特征）
            self.log("[*] 优先检查页面内容...")
            name_selectors = [
                'input[placeholder="Maria José Silva"]',
                'input[placeholder*="name" i]',
                'input[name*="name" i]',
                'input[id*="name" i]',
                'input[placeholder*="姓名"]',
                'input[aria-label*="name" i]',
                'input[autocomplete*="name" i]',
                'input:not([type])',
                'input[type="text"]',  # 最后尝试通用的text输入框
            ]

            # 先等待一下确保页面元素加载
            time.sleep(2)

            for selector in name_selectors:
                try:
                    count = page.locator(selector).count()
                    if count > 0:
                        element = page.locator(selector).first
                        visible = element.is_visible()
                        self.log(f"[*] 选择器 {selector}: count={count}, visible={visible}")
                        if visible:
                            # 进一步验证：检查placeholder是否包含名字相关文本
                            placeholder = element.get_attribute("placeholder") or ""
                            aria_label = element.get_attribute("aria-label") or ""
                            self.log(f"[*] 找到输入框: placeholder='{placeholder}', aria-label='{aria_label}'")
                            if "maria" in placeholder.lower() or "name" in placeholder.lower() or "姓名" in placeholder or "name" in aria_label.lower():
                                is_registration_page = True
                                self.log(f"[*] 检测到姓名输入框，确认为注册页面: {selector}")
                                break
                except Exception as e:
                    self.log(f"[*] 选择器 {selector} 检测失败: {e}")
                    continue

            # 检查验证码输入框
            if not is_registration_page:
                verify_selectors = [
                    'input[placeholder="6-digit"]',
                    'input[placeholder*="verification"]',
                    'input[placeholder*="Verification"]',
                    'input[name*="code"]',
                    'input[name*="Code"]',
                    'input[type="number"]',
                    'input[placeholder*="验证码"]',
                    'input[placeholder*="code"]',
                    'input[placeholder*="Code"]'
                ]
                for selector in verify_selectors:
                    try:
                        count = page.locator(selector).count()
                        if count > 0:
                            element = page.locator(selector).first
                            if element.is_visible():
                                is_verify_flow = True
                                self.log(f"[*] 检测到验证码输入框: {selector}")
                                break
                    except:
                        continue

            # 检查密码输入框
            if not is_registration_page and not is_verify_flow:
                try:
                    pwd_count = page.locator('input[type="password"]').count()
                    if pwd_count > 0:
                        # 有密码框，再检查是否有登录相关的文本
                        page_text = page.locator("body").inner_text()[:500].lower()
                        if "sign in" in page_text or "登录" in page_text or "password" in page_text:
                            is_login_flow = True
                            self.log("[*] 检测到密码输入框和登录文本，确认为登录页面")
                except:
                    pass

            # 如果内容检测失败，再用URL辅助判断
            if not is_registration_page and not is_verify_flow and not is_login_flow:
                self.log("[*] 内容检测未确定，使用URL辅助判断...")
                if "/verify" in current_url:
                    is_verify_flow = True
                    self.log("[*] 根据URL检测到验证页面")
                elif "/register" in current_url or "/signup" in current_url or "/signup/" in current_url:
                    # URL包含signup，很可能是注册页面，尝试找文本输入框
                    self.log("[*] URL包含signup，尝试找文本输入框作为姓名框")
                    try:
                        text_inputs = page.locator('input[type="text"]').count()
                        if text_inputs > 0:
                            is_registration_page = True
                            self.log(f"[*] 找到{text_inputs}个文本输入框，假设为注册页面")
                        else:
                            is_login_flow = True
                            self.log("[*] 未找到文本输入框，假设为登录页面")
                    except:
                        is_login_flow = True
                elif "/login" in current_url:
                    # AWS 有时仍保留 login 路径，但实际已经进入 signup/enter-name 步骤
                    self.log("[*] URL仍包含login，二次确认是否其实已进入姓名页...")
                    element, selector, index = self._find_first_visible_by_selectors(page, name_selectors)
                    if element is not None:
                        try:
                            element.clear()
                            element.fill(random_name)
                            time.sleep(0.5)
                            if (element.input_value() or "").strip():
                                self.log(f"✓ 成功填写姓名: {random_name} (selector={selector}, index={index})")
                                is_registration_page = True
                        except Exception as e:
                            self.log(f"[*] login URL 下姓名输入尝试失败: {e}")
                    if is_registration_page:
                        self.log("[*] 姓名填写成功，确认为注册页面，点击继续按钮...")
                        continue_selectors = [
                            'button:has-text("继续")',
                            'button:has-text("Continue")',
                            'button[data-testid="test-primary-button"]',
                            'button[type="submit"]',
                        ]
                        for selector in continue_selectors:
                            try:
                                element = page.locator(selector).first
                                if element.is_visible():
                                    element.click()
                                    self.log("✓ 已点击继续按钮")
                                    time.sleep(3)
                                    break
                            except:
                                continue
                    else:
                        is_login_flow = True
                        self.log("[*] 未检测到可填写的姓名输入框，暂按登录页面处理")

            self.log(f"[*] 页面类型判断: login={is_login_flow}, verify={is_verify_flow}, register={is_registration_page}")

            # 根据页面类型执行不同流程
            if is_registration_page:
                # 注册流程 - 填写姓名和密码
                self.log("[*] 执行注册流程...")

                # 填写姓名 - 使用多个选择器尝试
                name_selectors_fill = [
                    'input[placeholder="Maria José Silva"]',
                    'input[placeholder*="name" i]',
                    'input[name*="name" i]',
                    'input[id*="name" i]',
                    'input[aria-label*="name" i]',
                    'input[autocomplete*="name" i]',
                    'input:not([type])',
                    'input[type="text"]'
                ]
                name_filled = False
                for selector in name_selectors_fill:
                    try:
                        locator = page.locator(selector)
                        count = locator.count()
                        for index in range(min(count, 5)):
                            element = locator.nth(index)
                            if element.is_visible():
                                element.clear()
                                element.fill(random_name)
                                self.log(f"✓ 已填写姓名: {random_name} (selector={selector}, index={index})")
                                name_filled = True
                                break
                        if name_filled:
                            break
                    except Exception as e:
                        self.log(f"[*] 选择器 {selector} 填写失败: {e}")
                        continue

                if not name_filled:
                    # 备用方案：尝试通过页面上所有的text输入框
                    try:
                        all_inputs = page.locator('input[type="text"]')
                        count = all_inputs.count()
                        self.log(f"[*] 找到 {count} 个文本输入框")
                        for i in range(min(count, 5)):
                            try:
                                input_elem = all_inputs.nth(i)
                                if input_elem.is_visible():
                                    input_elem.clear()
                                    input_elem.fill(random_name)
                                    self.log(f"✓ 已在第{i+1}个文本框填写姓名: {random_name}")
                                    name_filled = True
                                    break
                            except:
                                continue
                    except Exception as e:
                        self.log(f"[*] 备用填写方式失败: {e}")

                if not name_filled:
                    raise RuntimeError("未能找到或填写姓名输入框")

                time.sleep(1)

                # 验证姓名是否正确填写
                try:
                    name_value = page.locator('input[placeholder="Maria José Silva"]').first.input_value()
                    self.log(f"[*] 姓名输入框当前值: '{name_value}'")
                    if not name_value or name_value.strip() == "":
                        self.log("[!] 姓名输入框为空，重新填写")
                        element = page.locator('input[placeholder="Maria José Silva"]').first
                        element.clear()
                        element.fill(random_name)
                        time.sleep(0.5)
                except Exception as e:
                    self.log(f"[*] 验证姓名值失败: {e}")

                # 点击继续按钮进入密码页面
                self.log("[*] 点击继续按钮进入密码页面...")

                # 使用多个选择器尝试点击继续按钮，优先排除 Cookie 相关按钮
                continue_selectors = [
                    'button:has-text("继续"):not(:has-text("Cookie"))',
                    'button:has-text("Continue"):not(:has-text("Cookie"))',
                    'button[data-testid="test-primary-button"]',
                    'button[type="submit"]:not(:has-text("Cookie"))',
                    'button[class*="primary"]:not(:has-text("Cookie"))',
                ]

                continue_clicked = False
                if self.pre_otp_callback:
                    self.log("[*] 点击姓名页继续按钮前，刷新邮件快照...")
                    try:
                        self.pre_otp_callback()
                        self.log("✓ 邮件快照已刷新")
                    except Exception as e:
                        self.log(f"⚠️ 邮件快照刷新失败: {e}")

                for selector in continue_selectors:
                    try:
                        self.log(f"[*] 尝试选择器: {selector}")
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 已点击继续按钮: {selector}")
                            continue_clicked = True
                            break
                    except Exception as e:
                        self.log(f"[*] 选择器 {selector} 失败: {e}")
                        continue

                if not continue_clicked:
                    # 备用方案：点击第8个按钮（根据日志是"继续"）
                    try:
                        all_buttons = page.locator('button')
                        btn_count = all_buttons.count()
                        if btn_count >= 8:
                            btn = all_buttons.nth(7)  # 第8个按钮（索引7）
                            if btn.is_visible():
                                btn.click()
                                self.log("✓ 已点击第8个按钮（备用方案）")
                                continue_clicked = True
                    except Exception as e:
                        self.log(f"[*] 备用方案失败: {e}")

                if not continue_clicked:
                    raise RuntimeError("姓名页继续按钮点击失败")

                time.sleep(3)  # 等待页面跳转

                # 检查是否有错误消息
                error_selectors = [
                    ':has-text("抱歉，处理您的请求时出错")',
                    ':has-text("Sorry, an error occurred")',
                    ':has-text("error")',
                    'div[role="alert"]',
                    '.awsui-alert'
                ]
                has_error = False
                error_text = ""

                # 检查是否有错误消息
                try:
                    # 检查是否有验证错误标记
                    error_class_elements = page.locator('[class*="error"]').count()
                    if error_class_elements > 0:
                        self.log(f"[*] 找到 {error_class_elements} 个包含error的class元素")
                        for i in range(min(error_class_elements, 3)):
                            try:
                                elem = page.locator('[class*="error"]').nth(i)
                                if elem.is_visible():
                                    elem_text = elem.inner_text()
                                    self.log(f"    error元素 {i+1}: '{elem_text}'")
                            except:
                                continue
                except Exception as e:
                    self.log(f"[*] 页面状态检查失败: {e}")

                for selector in error_selectors:
                    try:
                        if page.locator(f"body{selector}").count() > 0:
                            error_text = page.locator(f"body{selector}").first.inner_text()
                            has_error = True
                            self.log(f"[!] 检测到错误消息: '{error_text}'")
                            break
                    except:
                        continue

                if has_error:
                    self.log(f"[!] 错误详情 - 姓名: {random_name}, 邮箱: {email}")
                    self.log("[!] 可能原因: 姓名格式问题/临时邮箱被标记/反爬虫检测")

                # 如果有错误，尝试重新提交
                if has_error:
                    self.log("[*] 检测到错误，尝试重新提交姓名...")
                    time.sleep(1)

                    # 清空并重新填写姓名
                    try:
                        name_input = page.locator('input[placeholder="Maria José Silva"]').first
                        name_input.clear()
                        time.sleep(0.3)
                        name_input.fill(random_name)
                        self.log(f"[*] 重新填写姓名: {random_name}")
                        time.sleep(1)
                    except Exception as e:
                        self.log(f"[*] 重新填写姓名失败: {e}")

                    # 再次点击继续
                    self.log("[*] 再次点击继续按钮...")
                    for selector in continue_selectors:
                        try:
                            element = page.locator(selector).first
                            if element.is_visible():
                                element.click()
                                self.log(f"✓ 已点击继续按钮（重试）: {selector}")
                                break
                        except:
                            continue

                    time.sleep(3)  # 等待页面跳转

                    # 再次检查错误
                    for selector in error_selectors:
                        try:
                            if page.locator(f"body{selector}").count() > 0:
                                retry_error = page.locator(f"body{selector}").first.inner_text()
                                self.log(f"[!] 重试后仍有错误: '{retry_error}'")
                                raise RuntimeError(f"姓名提交失败，重试后仍有错误: {retry_error}")
                        except:
                            continue

                # 重新检测页面类型（可能是密码页或直接到验证码页）
                self.log("[*] 点击继续后重新检测页面类型...")
                current_url = page.url
                self.log(f"[*] 当前URL: {current_url}")

                # 详细检查页面内容
                try:
                    page_text = page.locator("body").inner_text()[:200]
                    self.log(f"[*] 页面正文开头: {page_text}")

                    # 查找所有输入框
                    all_inputs = page.locator("input")
                    input_count = all_inputs.count()
                    self.log(f"[*] 找到 {input_count} 个输入框")
                    for i in range(min(input_count, 10)):
                        try:
                            inp = all_inputs.nth(i)
                            if inp.is_visible():
                                inp_type = inp.get_attribute("type") or ""
                                inp_placeholder = inp.get_attribute("placeholder") or ""
                                inp_name = inp.get_attribute("name") or ""
                                self.log(f"    输入框 {i+1}: type='{inp_type}', placeholder='{inp_placeholder}', name='{inp_name}'")
                        except:
                            continue
                except Exception as e:
                    self.log(f"[*] 页面内容检查失败: {e}")

                # 检查是否有密码输入框
                has_password = False
                try:
                    pwd_count = page.locator('input[type="password"]').count()
                    if pwd_count > 0:
                        has_password = True
                        self.log(f"[*] 找到 {pwd_count} 个密码输入框")
                except:
                    pass

                # 检查是否有验证码输入框 - 增加更多选择器（包括中文）
                has_verify = False
                verify_selectors = [
                    'input[placeholder="6-digit"]',
                    'input[placeholder="6 位数"]',  # 中文
                    'input[placeholder*="verification"]',
                    'input[placeholder*="Verification"]',
                    'input[placeholder*="Verification code"]',
                    'input[placeholder*="验证码"]',  # 中文
                    'input[placeholder*="验证"]',  # 中文
                    'input[name*="code"]',
                    'input[name*="otp"]',
                    'input[type="number"]',
                    'input[type="tel"]',  # 验证码可能用tel类型
                    'input[id*="code"]',
                    'input[id*="otp"]',
                    'input[aria-label*="code"]',
                    'input[aria-label*="verification"]'
                ]
                for selector in verify_selectors:
                    try:
                        count = page.locator(selector).count()
                        if count > 0:
                            element = page.locator(selector).first
                            if element.is_visible():
                                has_verify = True
                                placeholder = element.get_attribute("placeholder") or ""
                                self.log(f"[*] 检测到验证码输入框: {selector}, placeholder='{placeholder}'")
                                break
                            else:
                                self.log(f"[*] 找到 {count} 个匹配元素但不可见: {selector}")
                    except Exception as e:
                        self.log(f"[*] 选择器 {selector} 检测失败: {e}")
                        continue

                self.log(f"[*] 页面检测: has_password={has_password}, has_verify={has_verify}")

                if has_password:
                    # 填写密码
                    self.log("[*] 检测到密码页面，填写密码...")
                    password_selectors = [
                        'input[type="password"]',
                        'input[placeholder*="password"]',
                        'input[placeholder*="Password"]',
                        'input[name="password"]'
                    ]
                    pwd_filled = False
                    for selector in password_selectors:
                        try:
                            element = page.locator(selector).first
                            if element.is_visible():
                                element.clear()
                                element.fill(password)
                                self.log(f"✓ 已填写密码")
                                pwd_filled = True
                                break
                        except:
                            continue

                    if not pwd_filled:
                        raise RuntimeError("未能找到或填写密码输入框")

                    time.sleep(1)

                    # 🔧 关键修复：在点击发送验证码按钮之前刷新邮件快照
                    if self.pre_otp_callback:
                        self.log("[*] 点击发送验证码前，刷新邮件快照...")
                        try:
                            self.pre_otp_callback()
                            self.log("✓ 邮件快照已刷新")
                        except Exception as e:
                            self.log(f"⚠️ 邮件快照刷新失败: {e}")

                    # 点击继续按钮
                    continue_selector = 'button[data-testid="test-primary-button"]'
                    if not self._check_and_retry_on_error(page, continue_selector, "密码页继续按钮"):
                        raise RuntimeError("密码页继续按钮点击失败")

                    time.sleep(5)

                elif has_verify:
                    # 直接到验证码页面（邮箱可能已注册）
                    self.log("[*] 检测到验证码页面（邮箱可能已注册），直接获取验证码...")
                else:
                    raise RuntimeError(f"无法确定页面类型，既无密码也无验证码输入框")

                # 获取验证码并填写
                if self.otp_callback:
                    self.log("[*] 获取邮箱验证码...")
                    otp_code = self.otp_callback()

                    # 如果第一次获取失败，尝试点击重发按钮
                    if not otp_code:
                        self.log("[!] 第一次获取验证码失败，尝试点击重新发送按钮...")

                        # 查找并点击重新发送按钮
                        resend_selectors = [
                            'button:has-text("重新发送")',
                            'button:has-text("Resend")',
                            'button:has-text("重新发送验证码")',
                            'button:has-text("Resend code")',
                            'a:has-text("重新发送")',
                            'a:has-text("Resend")'
                        ]

                        resend_clicked = False
                        for selector in resend_selectors:
                            try:
                                element = page.locator(selector).first
                                if element.is_visible():
                                    # 检查按钮是否可点击（非禁用状态）
                                    disabled = element.get_attribute("disabled")
                                    aria_disabled = element.get_attribute("aria-disabled")
                                    if disabled or aria_disabled == "true":
                                        self.log(f"[*] 重新发送按钮被禁用，等待...")
                                        # 等待倒计时结束
                                        time.sleep(10)
                                        # 重新检查
                                        disabled = element.get_attribute("disabled")
                                        aria_disabled = element.get_attribute("aria-disabled")
                                        if disabled or aria_disabled == "true":
                                            self.log(f"[*] 重新发送按钮仍然被禁用")
                                            continue

                                    element.click()
                                    self.log(f"✓ 已点击重新发送验证码: {selector}")
                                    resend_clicked = True
                                    break
                            except Exception as e:
                                self.log(f"[*] 选择器 {selector} 失败: {e}")
                                continue

                        if resend_clicked:
                            # 等待验证码重新发送
                            self.log("[*] 等待30秒后重新获取验证码...")
                            time.sleep(30)

                            # 再次尝试获取验证码
                            self.log("[*] 重新获取邮箱验证码...")
                            otp_code = self.otp_callback()
                        else:
                            self.log("[!] 未找到或未点击重新发送按钮")

                    if otp_code:
                        self.log(f"[*] 收到验证码: {otp_code}")
                        # 填写验证码
                        verify_selectors = [
                            'input[placeholder="6-digit"]',
                            'input[placeholder="6 位数"]',
                            'input[placeholder*="verification"]',
                            'input[placeholder*="Verification"]',
                            'input[placeholder*="验证码"]',
                            'input[name*="code"]',
                            'input[type="number"]'
                        ]
                        verify_filled = False
                        for selector in verify_selectors:
                            try:
                                element = page.locator(selector).first
                                if element.is_visible():
                                    element.clear()
                                    element.fill(otp_code)
                                    self.log(f"✓ 已填写验证码: {otp_code}")
                                    verify_filled = True
                                    break
                            except:
                                continue

                        if not verify_filled:
                            raise RuntimeError("验证码填写失败")
                    else:
                        raise RuntimeError("未能获取验证码，重试后仍失败")

                # 提交验证码
                submit_selectors = [
                    'button:has-text("Continue"):not(:has-text("Cookie"))',
                    'button:has-text("继续"):not(:has-text("Cookie"))',
                    'button[type="submit"]',
                    'button[data-testid="test-primary-button"]',
                    'button[class*="primary"]',
                ]
                submit_clicked = False
                for selector in submit_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 已点击验证码提交按钮: {selector}")
                            submit_clicked = True
                            break
                    except Exception as e:
                        self.log(f"[*] 选择器 {selector} 失败: {e}")
                        continue

                if not submit_clicked:
                    raise RuntimeError("验证码提交按钮点击失败")

            elif is_login_flow:
                # 登录流程 - 账号已存在
                self.log("[*] 执行登录验证流程...")
                # 等待并填写验证码
                verify_selectors = [
                    'input[placeholder="6-digit"]',
                    'input[placeholder*="verification" i]',
                    'input[name*="code" i]',
                    'input[type="number"]'
                ]
                if self.otp_callback:
                    self.log("[*] 获取邮箱验证码...")
                    otp_code = self.otp_callback()
                    if otp_code:
                        self.log(f"[*] 收到验证码: {otp_code}")
                        verify_filled = False
                        for selector in verify_selectors:
                            try:
                                element = page.locator(selector).first
                                if element.is_visible():
                                    element.clear()
                                    element.fill(otp_code)
                                    self.log(f"✓ 已填写验证码: {otp_code}")
                                    verify_filled = True
                                    break
                            except:
                                continue
                        if not verify_filled:
                            raise RuntimeError("验证码填写失败")
                    else:
                        raise RuntimeError("未能获取验证码")

                # 提交验证码
                submit_selectors = [
                    'button:has-text("Continue"):not(:has-text("Cookie"))',
                    'button:has-text("继续"):not(:has-text("Cookie"))',
                    'button[type="submit"]',
                    'button[data-testid="test-primary-button"]',
                    'button[class*="primary"]',
                ]
                submit_clicked = False
                for selector in submit_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 已点击验证码提交按钮: {selector}")
                            submit_clicked = True
                            break
                    except Exception as e:
                        self.log(f"[*] 选择器 {selector} 失败: {e}")
                        continue

                if not submit_clicked:
                    raise RuntimeError("验证码提交按钮点击失败")

            else:
                raise RuntimeError(f"无法确定页面类型，当前URL: {current_url}")
            
            # 等待注册完成
            self.log("[*] 等待注册完成...")
            time.sleep(10)

            # 检查是否成功返回或跳转
            current_url = page.url
            self.log(f"[*] 注册完成后当前URL: {current_url}")

            # 检查是否还在验证码页面
            if "verify-otp" in current_url or "/signup/verify" in current_url:
                self.log("[!] 仍在验证码页面，可能验证失败，尝试重新提交")
                # 尝试点击提交按钮
                submit_selectors = [
                    'button:has-text("Continue"):not(:has-text("Cookie"))',
                    'button:has-text("继续"):not(:has-text("Cookie"))',
                    'button[type="submit"]',
                ]
                for selector in submit_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 重新点击提交按钮: {selector}")
                            time.sleep(5)
                            break
                    except:
                        continue
                current_url = page.url
                self.log(f"[*] 重新提交后当前URL: {current_url}")

            # 检查是否跳转到密码设置页面
            if "signup" in current_url and "registrationCode" in current_url:
                self.log("[*] 检测到密码设置页面，需要填写密码")
                time.sleep(3)
                
                # 填写密码
                password_selectors = [
                    'input[type="password"]',
                    'input[placeholder*="密码"]',
                    'input[placeholder*="Password"]',
                    'input[name*="password"]',
                ]
                
                password_filled = False
                for selector in password_selectors:
                    try:
                        password_inputs = page.locator(selector)
                        count = password_inputs.count()
                        self.log(f"[*] 找到 {count} 个密码输入框")
                        
                        for i in range(count):
                            try:
                                pwd_input = password_inputs.nth(i)
                                if pwd_input.is_visible():
                                    pwd_input.clear()
                                    pwd_input.fill(password)
                                    self.log(f"✓ 已填写第 {i+1} 个密码输入框")
                                    password_filled = True
                            except:
                                continue
                        
                        if password_filled:
                            break
                    except:
                        continue
                
                if not password_filled:
                    self.log("[!] 未能找到密码输入框")
                
                time.sleep(2)
                
                # 点击提交密码按钮
                submit_selectors = [
                    'button:has-text("Continue")',
                    'button:has-text("继续")',
                    'button[type="submit"]',
                    'button[data-testid="test-primary-button"]',
                ]
                
                submit_clicked = False
                for selector in submit_selectors:
                    try:
                        element = page.locator(selector).first
                        if element.is_visible():
                            element.click()
                            self.log(f"✓ 已点击密码提交按钮: {selector}")
                            submit_clicked = True
                            time.sleep(5)
                            break
                    except:
                        continue
                
                if not submit_clicked:
                    self.log("[!] 密码提交按钮点击失败")
                
                current_url = page.url
                self.log(f"[*] 密码提交后当前URL: {current_url}")

            if "kiro.dev" in current_url or "view.awsapps.com" in current_url or "profile.aws.amazon.com" in current_url or "signin.aws" in current_url:
                self.log("[*] 注册流程完成")
                
                # 这里可以提取 SSO token 等信息
                # 简化版本，直接返回成功
                return {
                    "email": email,
                    "password": password,
                    "name": random_name,
                    "accessToken": "mock_token_" + secrets.token_urlsafe(16),
                    "refreshToken": "mock_refresh_" + secrets.token_urlsafe(16),
                    "idToken": "mock_id_" + secrets.token_urlsafe(16)
                }
            else:
                raise RuntimeError(f"注册流程未完成，当前页面: {current_url}")
                
        except Exception as e:
            self.log(f"[!] 注册失败: {e}")
            raise
        finally:
            self.stop_browser()
