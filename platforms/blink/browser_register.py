"""blink.new 基于浏览器的注册方案 - 绕过 API bot 检测"""
from __future__ import annotations

import time
import random
import re
from typing import Any, Callable, Optional

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False

from platforms.blink.core import BLINK_BASE, BLINK_PRICE_IDS


class BlinkBrowserRegister:
    """基于浏览器的 Blink 注册器，绕过 API bot 检测"""

    def __init__(self, *, proxy: str | None = None, log_fn: Callable[[str], None] = print):
        self.proxy = proxy
        self.log = log_fn
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()

    def start(self) -> bool:
        """启动浏览器"""
        if not PLAYWRIGHT_AVAILABLE:
            self.log("❌ Playwright 不可用，请安装: pip install playwright")
            return False

        try:
            self.log("[浏览器] 启动 Playwright...")
            self.playwright = sync_playwright().start()

            # 使用真实 Chrome 路径（如果可用）或 Chromium
            launch_options = {
                "headless": True,
                "args": [
                    "--disable-blink-features=AutomationControlled",
                    "--disable-features=IsolateOrigins,site-per-process",
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-web-security",
                    "--disable-features=VizDisplayCompositor",
                ]
            }

            if self.proxy:
                launch_options["proxy"] = {"server": self.proxy}

            self.browser = self.playwright.chromium.launch(**launch_options)

            # 创建上下文，模拟真实浏览器
            self.context = self.browser.new_context(
                viewport={"width": 1920, "height": 1080},
                user_agent=(
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/133.0.0.0 Safari/537.36"
                ),
                locale="en-US",
                timezone_id="America/New_York",
                permissions=["geolocation"],
                geolocation={"latitude": 40.7128, "longitude": -74.0060},
            )

            self.page = self.context.new_page()

            # 注入反检测脚本
            self.page.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => false
                });
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['en-US', 'en']
                });
                window.chrome = {
                    runtime: {}
                };
            """)

            self.log("[浏览器] 启动成功")
            return True

        except Exception as e:
            self.log(f"[浏览器] 启动失败: {e}")
            return False

    def stop(self) -> None:
        """停止浏览器"""
        try:
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            self.log("[浏览器] 已关闭")
        except Exception:
            pass

    def step1_send_magic_link(self, email: str) -> bool:
        """通过浏览器发送魔法链接"""
        try:
            self.log(f"[浏览器] Step1: 访问注册页面...")
            self.page.goto(f"{BLINK_BASE}/sign-up", timeout=30000)
            time.sleep(random.uniform(1, 2))

            self.log(f"[浏览器] Step1: 填写邮箱: {email}")
            # 查找邮箱输入框
            email_input = self.page.wait_for_selector('input[type="email"], input[name="email"], input[placeholder*="email" i]', timeout=10000)

            if not email_input:
                # 尝试其他选择器
                email_input = self.page.query_selector('input[type="text"]')
                if email_input:
                    self.log("[浏览器] 使用通用文本输入框")

            if not email_input:
                self.log("[浏览器] 未找到邮箱输入框")
                return False

            # 模拟人类输入
            email_input.click()
            time.sleep(random.uniform(0.1, 0.3))
            email_input.fill("")
            for char in email:
                email_input.type(char, delay=random.uniform(50, 150))
            time.sleep(random.uniform(0.3, 0.5))

            # 查找提交按钮
            self.log("[浏览器] 查找提交按钮...")
            submit_button = self.page.query_selector('button[type="submit"], button:has-text("Sign"), button:has-text("Continue"), button:has-text("Send")')

            if not submit_button:
                # 尝试通过 JavaScript 查找
                submit_button = self.page.evaluate("""
                    () => {
                        const buttons = Array.from(document.querySelectorAll('button'));
                        return buttons.find(btn => {
                            const text = (btn.innerText || '').toLowerCase();
                            return text.includes('sign') || text.includes('continue') || text.includes('send') || text.includes('get started');
                        });
                    }
                """)

            if not submit_button:
                self.log("[浏览器] 未找到提交按钮")
                return False

            # 点击提交
            self.log("[浏览器] 点击提交按钮...")
            self.page.evaluate("btn => btn.click()", submit_button)
            time.sleep(random.uniform(1, 2))

            # 检查是否有错误
            error_element = self.page.query_selector('.error, [role="alert"], .error-message')
            if error_element:
                error_text = error_element.inner_text()
                self.log(f"[浏览器] 错误: {error_text}")
                return False

            # 检查网络请求
            self.log("[浏览器] 等待魔法链接发送...")
            time.sleep(random.uniform(2, 3))

            # 检查是否有成功提示
            success_element = self.page.query_selector(':text("magic"), :text("link"), :text("sent"), :text("check your email")')
            if success_element:
                self.log("[浏览器] ✅ 魔法链接发送成功")
                return True

            # 检查是否被重定向
            current_url = self.page.url
            if "magic" in current_url.lower() or "auth" in current_url.lower() or "verify" in current_url.lower():
                self.log("[浏览器] ✅ 检测到重定向，可能已发送")
                return True

            self.log("[浏览器] ⚠️ 无法确认是否成功，但已尝试提交")
            return True

        except Exception as e:
            self.log(f"[浏览器] Step1 失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def step2_redeem_magic_link(self, token: str, email: str) -> dict[str, Any]:
        """通过浏览器兑换魔法链接"""
        try:
            self.log(f"[浏览器] Step2: 访问魔法链接...")
            magic_url = f"{BLINK_BASE}/auth?magic_token={token}&email={email}"
            self.page.goto(magic_url, timeout=30000)
            time.sleep(random.uniform(2, 3))

            # 检查是否成功
            current_url = self.page.url
            if "dashboard" in current_url.lower() or "app" in current_url.lower():
                self.log("[浏览器] ✅ 魔法链接兑换成功")

                # 从 localStorage 或 cookies 获取 token
                local_storage = self.page.evaluate("() => JSON.stringify(localStorage)")
                cookies = self.context.cookies()

                return {
                    "success": True,
                    "customToken": "",
                    "user": {"id": ""},
                    "workspaceSlug": "",
                    "local_storage": local_storage,
                    "cookies": cookies,
                }

            self.log("[浏览器] ⚠️ 无法确认兑换结果")
            return {"success": False, "error": "兑换失败"}

        except Exception as e:
            self.log(f"[浏览器] Step2 失败: {e}")
            return {"success": False, "error": str(e)}

    def extract_tokens_from_page(self) -> dict[str, str]:
        """从页面提取认证 tokens"""
        try:
            # 从 localStorage 提取
            local_storage = self.page.evaluate("""
                () => {
                    const result = {};
                    for (let i = 0; i < localStorage.length; i++) {
                        const key = localStorage.key(i);
                        result[key] = localStorage.getItem(key);
                    }
                    return result;
                }
            """)

            # 从 cookies 提取
            cookies = {cookie["name"]: cookie["value"] for cookie in self.context.cookies()}

            return {
                "local_storage": local_storage,
                "cookies": cookies,
            }

        except Exception as e:
            self.log(f"[浏览器] 提取 tokens 失败: {e}")
            return {"local_storage": {}, "cookies": {}}


class BlinkBrowserProtocolWorker:
    """基于浏览器的 Blink 注册 worker"""

    def __init__(self, *, proxy: str | None = None, log_fn: Callable[[str], None] = print):
        self.proxy = proxy
        self.log = log_fn

    def run(
        self,
        *,
        email: str,
        link_callback: Optional[Callable[[], str]] = None,
    ) -> dict:
        """完整注册流程"""
        result = {
            "success": False,
            "email": email,
            "error": None,
        }

        register = BlinkBrowserRegister(proxy=self.proxy, log_fn=self.log)

        try:
            with register:
                # Step 1: 发送魔法链接
                if not register.step1_send_magic_link(email):
                    result["error"] = "发送魔法链接失败"
                    return result

                # Step 2: 等待邮件
                if not link_callback:
                    result["error"] = "link_callback is required"
                    return result

                self.log("等待魔法链接...")
                raw = link_callback()
                if not raw:
                    result["error"] = "获取魔法链接超时"
                    return result

                # 提取 token
                m = re.search(r'magic_token=([a-f0-9]{64})', raw)
                if not m:
                    result["error"] = f"无法提取 magic_token: {raw[:200]}"
                    return result

                token = m.group(1)
                self.log(f"magic_token={token[:16]}...")

                # Step 3: 兑换魔法链接
                redeem_result = register.step2_redeem_magic_link(token, email)
                if not redeem_result.get("success"):
                    result["error"] = redeem_result.get("error", "兑换魔法链接失败")
                    return result

                # Step 4: 提取 tokens
                tokens = register.extract_tokens_from_page()
                result["success"] = True
                result["tokens"] = tokens
                result["custom_token"] = token

                self.log("[浏览器] 注册流程完成")
                return result

        except Exception as e:
            result["error"] = str(e)
            import traceback
            traceback.print_exc()
            return result
