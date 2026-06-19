"""
Kiro / AWS Builder ID 注册 - TES 增强版本
核心思路：真实浏览器执行 profile 页面，提取 TES 工件，然后用于 send-otp
解决根本问题：建立真实的 TES 信任链
"""

import asyncio
import json
import time
import uuid
import random
from typing import Optional, Dict, Any, Tuple
from playwright.async_api import async_playwright
from urllib.parse import urlparse, parse_qs

# 导入原有的 KiroRegister 作为基础
from kiro_core import KiroRegister

class KiroTSEnhanced(KiroRegister):
    """TES 增强版 Kiro 注册器"""
    
    def __init__(self, proxy=None, tag="REG-TES"):
        super().__init__(proxy, tag)
        self.browser = None
        self.context = None
        self.page = None
        self._real_browser_data = None
        
    async def _start_browser(self):
        """启动真实浏览器"""
        self.log("🚀 启动真实浏览器...")
        playwright = await async_playwright().start()
        
        # 浏览器启动参数
        launch_args = {
            "headless": False,  # 先用有头模式调试
            "args": [
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-blink-features=AutomationControlled",
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor"
            ]
        }
        
        if self.proxy:
            launch_args["proxy"] = {"server": self.proxy}
            
        self.browser = await playwright.chromium.launch(**launch_args)
        
        # 创建浏览器上下文
        context_args = {
            "viewport": {"width": 1440, "height": 900},
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "locale": "zh-CN",
            "timezone_id": "Asia/Shanghai"
        }
        
        self.context = await self.browser.new_context(**context_args)
        
        # 注入反检测脚本
        await self.context.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
            Object.defineProperty(navigator, 'languages', {get: () => ['zh-CN', 'zh', 'en']});
            window.chrome = {runtime: {}};
        """)
        
        self.page = await self.context.new_page()
        self.log("✅ 浏览器启动成功")
        
    async def _sync_cookies_to_browser(self):
        """将 HTTP 会话的 cookies 同步到浏览器"""
        self.log("🔄 同步 cookies 到浏览器...")
        
        # 清空浏览器现有 cookies
        await self.context.clear_cookies()
        
        # 从 HTTP 会话同步 cookies
        for cookie in self.s.cookies:
            if "amazon.com" in cookie.domain or "signin.aws" in cookie.domain:
                try:
                    await self.context.add_cookies([{
                        "name": cookie.name,
                        "value": cookie.value,
                        "domain": cookie.domain,
                        "path": cookie.path or "/",
                        "httpOnly": cookie.has_nonstandard_attr('HttpOnly'),
                        "secure": cookie.has_nonstandard_attr('Secure')
                    }])
                except Exception as e:
                    self.log(f"  ⚠️ Cookie 同步失败 {cookie.name}: {e}")
                    
        self.log("✅ Cookies 同步完成")
        
    async def _execute_profile_page(self):
        """真实执行 profile 页面，生成 TES 工件"""
        self.log("🌐 真实执行 profile 页面...")
        
        if not self.profile_wf_id:
            self.log("❌ 缺少 workflowID")
            return None
            
        profile_url = f"https://profile.aws.amazon.com/?workflowID={self.profile_wf_id}"
        
        # 访问 profile 页面
        await self.page.goto(profile_url, wait_until="networkidle")
        self.log(f"✅ Profile 页面加载完成: {profile_url}")
        
        # 等待页面完全加载
        await asyncio.sleep(3)
        
        # 模拟真实用户行为
        await self._simulate_user_behavior()
        
        # 等待页面 JS 执行完成
        await asyncio.sleep(2)
        
        # 提取真实的浏览器数据
        real_browser_data = await self._extract_real_browser_data()
        
        self.log("✅ Profile 页面真实执行完成")
        return real_browser_data
        
    async def _simulate_user_behavior(self):
        """模拟真实用户行为"""
        self.log("👤 模拟用户行为...")
        
        # 随机滚动
        await self.page.mouse.wheel(0, random.randint(200, 500))
        await asyncio.sleep(random.uniform(0.5, 1.5))
        
        await self.page.mouse.wheel(0, random.randint(-300, -100))
        await asyncio.sleep(random.uniform(0.3, 1.0))
        
        # 随机移动鼠标
        for _ in range(random.randint(2, 5)):
            x = random.randint(100, 1200)
            y = random.randint(100, 700)
            await self.page.mouse.move(x, y)
            await asyncio.sleep(random.uniform(0.1, 0.3))
            
        # 模拟输入框聚焦（如果存在）
        try:
            email_input = await self.page.wait_for_selector('input[type="email"]', timeout=5000)
            if email_input:
                await email_input.click()
                await asyncio.sleep(random.uniform(0.5, 1.0))
        except:
            pass
            
        self.log("✅ 用户行为模拟完成")
        
    async def _extract_real_browser_data(self):
        """提取真实浏览器数据"""
        self.log("🔍 提取真实浏览器数据...")
        
        # 执行 JavaScript 提取浏览器指纹
        js_code = """
        () => {
            // 提取真实的浏览器指纹
            const getRealFingerprint = () => {
                // 这里调用页面内真实的指纹生成函数
                if (typeof window.getFingerprint === 'function') {
                    return window.getFingerprint();
                }
                
                // 如果没有现成函数，尝试从 DOM 中提取
                try {
                    const scripts = document.querySelectorAll('script');
                    for (let script of scripts) {
                        if (script.textContent && script.textContent.includes('fingerprint')) {
                            // 尝试提取指纹相关代码
                            const match = script.textContent.match(/fingerprint['"]?\\s*[:=]\\s*['"]([^'"]+)['"]/);
                            if (match) return match[1];
                        }
                    }
                } catch (e) {
                    console.error('提取指纹失败:', e);
                }
                
                return null;
            };
            
            // 提取页面性能数据
            const getPerformanceData = () => {
                const timing = performance.timing;
                return {
                    navigationStart: timing.navigationStart,
                    loadEventEnd: timing.loadEventEnd,
                    domContentLoadedEventEnd: timing.domContentLoadedEventEnd,
                    domInteractive: timing.domInteractive
                };
            };
            
            // 提取交互数据
            const getInteractionData = () => {
                const clicks = Array.from(document.querySelectorAll('[onclick]')).length;
                const inputs = document.querySelectorAll('input, textarea, select').length;
                return {
                    clicks: clicks,
                    inputs: inputs,
                    timeSpent: Date.now() - timing.navigationStart
                };
            };
            
            // 提取所有 cookies
            const getCookies = () => {
                const cookies = {};
                document.cookie.split(';').forEach(cookie => {
                    const [name, value] = cookie.trim().split('=');
                    if (name) cookies[name] = value || '';
                });
                return cookies;
            };
            
            return {
                fingerprint: getRealFingerprint(),
                performance: getPerformanceData(),
                interaction: getInteractionData(),
                cookies: getCookies(),
                userAgent: navigator.userAgent,
                location: window.location.href,
                referrer: document.referrer,
                timestamp: new Date().toISOString()
            };
        }
        """
        
        try:
            real_data = await self.page.evaluate(js_code)
            self.log(f"✅ 真实浏览器数据提取完成")
            self._real_browser_data = real_data
            return real_data
        except Exception as e:
            self.log(f"❌ 提取真实浏览器数据失败: {e}")
            return None
            
    async def _sync_browser_cookies_to_http(self):
        """将浏览器 cookies 同步回 HTTP 会话"""
        self.log("🔄 同步浏览器 cookies 回 HTTP 会话...")
        
        try:
            cookies = await self.context.cookies()
            for cookie in cookies:
                self.s.cookies.set(
                    cookie['name'], 
                    cookie['value'], 
                    domain=cookie['domain'].lstrip('.'),
                    path=cookie['path']
                )
            self.log("✅ 浏览器 cookies 同步完成")
        except Exception as e:
            self.log(f"❌ 浏览器 cookies 同步失败: {e}")
            
    def _construct_real_browser_data(self, real_data):
        """基于真实浏览器数据构造 browserData"""
        if not real_data:
            return self._browser_data(page_name="EMAIL_COLLECTION", event_type="PageSubmit", context="profile")
            
        # 使用真实数据构造 browserData
        bd = {
            "attributes": {
                "fingerprint": real_data.get("fingerprint", ""),
                "eventTimestamp": real_data.get("timestamp", time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())),
                "timeSpentOnPage": str(real_data.get("interaction", {}).get("timeSpent", 5000)),
                "eventType": "PageSubmit",
                "ubid": self._profile_ubid,
                "pageName": "EMAIL_COLLECTION"
            },
            "cookies": real_data.get("cookies", {})
        }
        
        if self._tes_visitor_id:
            bd["attributes"]["visitorId"] = self._tes_visitor_id
            
        return bd
        
    async def step7_send_otp_enhanced(self, email):
        """增强版 send-otp - 使用真实浏览器数据"""
        self.log(f"🎯 Step 7: 增强版 send-otp to {email}...")
        
        try:
            # 1. 启动真实浏览器
            await self._start_browser()
            
            # 2. 同步 cookies 到浏览器
            await self._sync_cookies_to_browser()
            
            # 3. 真实执行 profile 页面
            real_data = await self._execute_profile_page()
            
            # 4. 同步浏览器 cookies 回 HTTP 会话
            await self._sync_browser_cookies_to_http()
            
            # 5. 构造真实的 browserData
            bd = self._construct_real_browser_data(real_data)
            
            # 6. 发送 send-otp 请求
            payload = {
                "workflowState": self.profile_wf_state,
                "email": email,
                "browserData": bd
            }
            
            result = self._profile_post("/api/send-otp", payload)
            
            self.log("✅ 增强版 send-otp 完成")
            return result
            
        except Exception as e:
            self.log(f"❌ 增强版 send-otp 失败: {e}")
            return None
        finally:
            # 清理浏览器资源
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
                
    async def register_with_real_browser(self, email, full_name):
        """使用真实浏览器完整注册流程"""
        self.log("🚀 开始真实浏览器注册流程...")
        
        try:
            # Steps 1-6 使用原有 HTTP 方法
            redir = self.step1_kiro_init()
            if not redir: return None
            
            if not self.step2_get_wsh(redir): return None
            if not self.step3_signin_flow(email): return None
            if not self.step4_signup_flow(email): return None
            if not self.step5_get_tes_token(): return None
            if not self.step6_profile_load(): return None
            
            # Step 7 使用增强版（真实浏览器）
            result = await self.step7_send_otp_enhanced(email)
            if not result: return None
            
            # 后续步骤继续使用 HTTP 方法
            # 这里需要 OTP 验证，暂时省略
            
            return result
            
        except Exception as e:
            self.log(f"❌ 真实浏览器注册失败: {e}")
            return None
