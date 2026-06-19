"""
Kiro 混合解决方案 - 渐进式 TES 信任建立
策略：先用 HTTP 建立基础会话，再用真实浏览器建立 TES 信任
"""

import asyncio
import json
import time
import uuid
import random
from typing import Optional, Dict, Any
from playwright.async_api import async_playwright
from urllib.parse import urlparse

from kiro_core import KiroRegister

class KiroHybrid(KiroRegister):
    """混合方案：HTTP + 真实浏览器 TES 信任建立"""
    
    def __init__(self, proxy=None, tag="HYBRID"):
        super().__init__(proxy, tag)
        self.browser = None
        self.context = None
        self.page = None
        self._tes_trust_established = False
        
    async def _start_stealth_browser(self):
        """启动隐身浏览器"""
        self.log("🕵️ 启动隐身浏览器...")
        
        playwright = await async_playwright().start()
        
        # 更强的反检测启动参数
        launch_args = {
            "headless": False,  # 调试时用有头模式
            "args": [
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-blink-features=AutomationControlled",
                "--disable-web-security",
                "--disable-features=VizDisplayCompositor",
                "--disable-dev-shm-usage",
                "--disable-software-rasterizer",
                "--disable-gpu",
                "--window-size=1440,900",
                "--disable-background-timer-throttling",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
                "--disable-field-trial-config",
                "--disable-back-forward-cache",
                "--disable-ipc-flooding-protection"
            ]
        }
        
        if self.proxy:
            launch_args["proxy"] = {"server": self.proxy}
            
        self.browser = await playwright.chromium.launch(**launch_args)
        
        # 创建更真实的上下文
        context_args = {
            "viewport": {"width": 1440, "height": 900},
            "user_agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "locale": "zh-CN",
            "timezone_id": "Asia/Shanghai",
            "permissions": ["geolocation", "notifications"],
            "extra_http_headers": {
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                "Accept-Encoding": "gzip, deflate, br",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache"
            }
        }
        
        self.context = await self.browser.new_context(**context_args)
        
        # 注入更强的反检测脚本
        stealth_js = """
        // 移除 webdriver 标记
        Object.defineProperty(navigator, 'webdriver', {
            get: () => undefined,
        });
        
        // 伪装 plugins
        Object.defineProperty(navigator, 'plugins', {
            get: () => [
                {
                    0: {type: "application/x-google-chrome-pdf", suffixes: "pdf", description: "Portable Document Format"},
                    description: "Portable Document Format",
                    filename: "internal-pdf-viewer",
                    length: 1,
                    name: "Chrome PDF Plugin"
                }
            ],
        });
        
        // 伪装语言
        Object.defineProperty(navigator, 'languages', {
            get: () => ['zh-CN', 'zh', 'en-US', 'en'],
        });
        
        // 添加 chrome 对象
        window.chrome = {
            app: {},
            runtime: {},
            loadTimes: function() {},
            csi: function() {},
            app: {isInstalled: false},
        };
        
        // 伪装 permissions
        const originalQuery = window.navigator.permissions.query;
        window.navigator.permissions.query = (parameters) => (
            parameters.name === 'notifications' ?
                Promise.resolve({ state: Notification.permission }) :
                originalQuery(parameters)
        );
        
        // 移除自动化相关属性
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
        delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
        """
        
        await self.context.add_init_script(stealth_js)
        
        self.page = await self.context.new_page()
        self.log("✅ 隐身浏览器启动成功")
        
    async def _sync_session_to_browser(self):
        """完整同步 HTTP 会话到浏览器"""
        self.log("🔄 完整同步会话到浏览器...")
        
        # 同步 cookies
        await self.context.clear_cookies()
        for cookie in self.s.cookies:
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
        
        # 同步 localStorage（如果有）
        if hasattr(self, '_profile_storage_data'):
            await self.page.evaluate(f"""
                () => {{
                    const data = {json.dumps(self._profile_storage_data)};
                    for (const [key, value] of Object.entries(data)) {{
                        localStorage.setItem(key, value);
                    }}
                }}
            """)
            
        self.log("✅ 会话同步完成")
        
    async def _establish_tes_trust(self):
        """建立 TES 信任 - 核心方法"""
        self.log("🔐 建立 TES 信任...")
        
        if not self.profile_wf_id:
            self.log("❌ 缺少 workflowID")
            return False
            
        profile_url = f"https://profile.aws.amazon.com/?workflowID={self.profile_wf_id}"
        
        # 1. 访问 profile 页面
        await self.page.goto(profile_url, wait_until="networkidle")
        self.log(f"✅ Profile 页面加载: {profile_url}")
        
        # 2. 等待关键资源加载
        await self.page.wait_for_load_state("networkidle")
        await asyncio.sleep(2)
        
        # 3. 执行页面内可能的 TES 初始化脚本
        await self._execute_tes_init_scripts()
        
        # 4. 模拟真实用户交互
        await self._simulate_natural_interaction()
        
        # 5. 等待 TES 工件生成
        await asyncio.sleep(3)
        
        # 6. 验证 TES 信任是否建立
        trust_verified = await self._verify_tes_trust()
        
        if trust_verified:
            self._tes_trust_established = True
            self.log("✅ TES 信任建立成功")
        else:
            self.log("❌ TES 信任建立失败")
            
        return trust_verified
        
    async def _execute_tes_init_scripts(self):
        """执行可能的 TES 初始化脚本"""
        self.log("🔍 执行 TES 初始化脚本...")
        
        # 尝试找到并执行可能的 TES 相关脚本
        tes_scripts = [
            # 常见的 TES 初始化函数
            "if (typeof window.tesInit === 'function') window.tesInit();",
            "if (typeof window.initTelemetry === 'function') window.initTelemetry();",
            "if (typeof window.startTracking === 'function') window.startTracking();",
            "if (typeof window.awsTelemetry === 'function') window.awsTelemetry();",
        ]
        
        for script in tes_scripts:
            try:
                await self.page.evaluate(script)
            except:
                pass  # 忽略错误，继续执行其他脚本
                
        # 触发一些可能的事件
        events = ["load", "DOMContentLoaded", "readystatechange"]
        for event in events:
            try:
                await self.page.evaluate(f"document.dispatchEvent(new Event('{event}'));")
            except:
                pass
                
        self.log("✅ TES 初始化脚本执行完成")
        
    async def _simulate_natural_interaction(self):
        """模拟自然的用户交互"""
        self.log("👤 模拟自然用户交互...")
        
        # 随机滚动 - 模拟阅读页面
        scroll_actions = [
            (0, 300), (0, 200), (0, -150), (0, -100),
            (0, 400), (0, -200), (0, 100)
        ]
        
        for dx, dy in random.sample(scroll_actions, len(scroll_actions)):
            await self.page.mouse.wheel(dx, dy)
            await asyncio.sleep(random.uniform(0.3, 1.2))
            
        # 随机鼠标移动 - 模拟探索页面
        mouse_positions = [
            (200, 300), (400, 200), (600, 400), (800, 300),
            (1000, 350), (300, 500), (700, 250), (500, 450)
        ]
        
        for x, y in random.sample(mouse_positions, random.randint(4, 7)):
            await self.page.mouse.move(x, y)
            await asyncio.sleep(random.uniform(0.1, 0.4))
            
        # 尝试聚焦输入框
        try:
            # 等待并点击邮箱输入框
            email_input = await self.page.wait_for_selector('input[type="email"]', timeout=3000)
            if email_input:
                await email_input.click()
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
                # 模拟输入部分邮箱（增加真实性）
                await email_input.type("test", delay=random.uniform(50, 150))
                await asyncio.sleep(0.5)
                await email_input.press("Backspace")
                await asyncio.sleep(0.3)
        except:
            # 如果没有邮箱输入框，尝试其他输入框
            try:
                inputs = await self.page.query_selector_all('input')
                if inputs:
                    await inputs[0].click()
                    await asyncio.sleep(random.uniform(0.3, 0.8))
            except:
                pass
                
        # 模拟页面停留
        await asyncio.sleep(random.uniform(2, 4))
        
        self.log("✅ 自然交互模拟完成")
        
    async def _verify_tes_trust(self):
        """验证 TES 信任是否建立"""
        self.log("🔍 验证 TES 信任...")
        
        # 检查是否有 TES 相关的全局变量
        verification_js = """
        () => {
            const indicators = {
                hasTelemetry: typeof window.awsTelemetry !== 'undefined',
                hasTracking: typeof window.tracking !== 'undefined',
                hasFingerprint: typeof window.fingerprint !== 'undefined',
                hasVisitorId: typeof window.visitorId !== 'undefined',
                cookieCount: document.cookie.split(';').length,
                localStorageKeys: Object.keys(localStorage).length,
                sessionState: document.readyState
            };
            
            // 检查是否有 AWS 相关的 cookies
            const awsCookies = document.cookie.split(';').filter(cookie => 
                cookie.trim().startsWith('aws') || 
                cookie.trim().startsWith('ubid') ||
                cookie.trim().startsWith('session')
            ).length;
            
            indicators.awsCookieCount = awsCookies;
            
            return indicators;
        }
        """
        
        try:
            indicators = await self.page.evaluate(verification_js)
            self.log(f"📊 TES 指标: {indicators}")
            
            # 简单的信任评分
            trust_score = 0
            if indicators['awsCookieCount'] >= 3: trust_score += 2
            if indicators['cookieCount'] >= 5: trust_score += 1
            if indicators['localStorageKeys'] >= 2: trust_score += 1
            if indicators['hasTelemetry'] or indicators['hasTracking']: trust_score += 2
            
            self.log(f"📈 TES 信任评分: {trust_score}/6")
            return trust_score >= 4
            
        except Exception as e:
            self.log(f"❌ TES 验证失败: {e}")
            return False
            
    async def _extract_browser_session_data(self):
        """提取浏览器会话数据"""
        self.log("📤 提取浏览器会话数据...")
        
        extraction_js = """
        () => {
            // 提取所有 cookies
            const cookies = {};
            document.cookie.split(';').forEach(cookie => {
                const [name, value] = cookie.trim().split('=');
                if (name) cookies[name] = value || '';
            });
            
            // 提取 localStorage
            const localStorage = {};
            for (let i = 0; i < window.localStorage.length; i++) {
                const key = window.localStorage.key(i);
                if (key) localStorage[key] = window.localStorage.getItem(key);
            }
            
            // 提取 sessionStorage
            const sessionStorage = {};
            for (let i = 0; i < window.sessionStorage.length; i++) {
                const key = window.sessionStorage.key(i);
                if (key) sessionStorage[key] = window.sessionStorage.getItem(key);
            }
            
            // 尝试获取页面生成的 fingerprint
            let fingerprint = null;
            try {
                if (typeof window.getFingerprint === 'function') {
                    fingerprint = window.getFingerprint();
                } else if (typeof window.fingerprint === 'string') {
                    fingerprint = window.fingerprint;
                }
            } catch (e) {
                console.error('获取 fingerprint 失败:', e);
            }
            
            return {
                cookies,
                localStorage,
                sessionStorage,
                fingerprint,
                userAgent: navigator.userAgent,
                timestamp: new Date().toISOString()
            };
        }
        """
        
        try:
            session_data = await self.page.evaluate(extraction_js)
            self.log("✅ 浏览器会话数据提取完成")
            return session_data
        except Exception as e:
            self.log(f"❌ 会话数据提取失败: {e}")
            return None
            
    async def _sync_browser_session_to_http(self, session_data):
        """同步浏览器会话数据回 HTTP 会话"""
        self.log("🔄 同步浏览器会话回 HTTP...")
        
        if not session_data:
            return False
            
        try:
            # 同步 cookies
            for name, value in session_data.get('cookies', {}).items():
                self.s.cookies.set(name, value, domain=".amazon.com", path="/")
                
            # 保存存储数据供后续使用
            self._profile_storage_data = {
                'localStorage': session_data.get('localStorage', {}),
                'sessionStorage': session_data.get('sessionStorage', {}),
                'fingerprint': session_data.get('fingerprint')
            }
            
            self.log("✅ 浏览器会话同步完成")
            return True
            
        except Exception as e:
            self.log(f"❌ 会话同步失败: {e}")
            return False
            
    def _construct_enhanced_browser_data(self, session_data):
        """构造增强的 browserData"""
        if not session_data:
            return self._browser_data(page_name="EMAIL_COLLECTION", event_type="PageSubmit", context="profile")
            
        # 使用真实的浏览器数据
        bd = {
            "attributes": {
                "fingerprint": session_data.get('fingerprint', ''),
                "eventTimestamp": session_data.get('timestamp', time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())),
                "timeSpentOnPage": str(int((time.time() - self._profile_load_ts) * 1000) if self._profile_load_ts else 8000),
                "eventType": "PageSubmit",
                "ubid": self._profile_ubid,
                "pageName": "EMAIL_COLLECTION"
            },
            "cookies": session_data.get('cookies', {})
        }
        
        if self._tes_visitor_id:
            bd["attributes"]["visitorId"] = self._tes_visitor_id
            
        return bd
        
    async def step7_send_otp_hybrid(self, email):
        """混合版 send-otp"""
        self.log(f"🎯 Step 7: 混合版 send-otp to {email}...")
        
        try:
            # 1. 启动隐身浏览器
            await self._start_stealth_browser()
            
            # 2. 同步 HTTP 会话到浏览器
            await self._sync_session_to_browser()
            
            # 3. 建立 TES 信任
            if not await self._establish_tes_trust():
                self.log("❌ TES 信任建立失败，回退到原方案")
                return self.step7_send_otp(email)
                
            # 4. 提取浏览器会话数据
            session_data = await self._extract_browser_session_data()
            
            # 5. 同步回 HTTP 会话
            await self._sync_browser_session_to_http(session_data)
            
            # 6. 构造增强的 browserData
            bd = self._construct_enhanced_browser_data(session_data)
            
            # 7. 发送 send-otp 请求
            payload = {
                "workflowState": self.profile_wf_state,
                "email": email,
                "browserData": bd
            }
            
            result = self._profile_post("/api/send-otp", payload)
            
            if result and not result.get("errorCode"):
                self.log("✅ 混合版 send-otp 成功")
            else:
                self.log(f"❌ 混合版 send-otp 失败: {result}")
                
            return result
            
        except Exception as e:
            self.log(f"❌ 混合版 send-otp 异常: {e}")
            # 回退到原方案
            return self.step7_send_otp(email)
        finally:
            # 清理浏览器资源
            await self._cleanup_browser()
            
    async def _cleanup_browser(self):
        """清理浏览器资源"""
        try:
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            self.log("🧹 浏览器资源清理完成")
        except Exception as e:
            self.log(f"⚠️ 浏览器清理异常: {e}")

    async def register_hybrid(self, email, full_name):
        """混合注册流程"""
        self.log("🚀 开始混合注册流程...")
        
        try:
            # Steps 1-6: 使用 HTTP 建立基础会话
            redir = self.step1_kiro_init()
            if not redir: return None
            
            if not self.step2_get_wsh(redir): return None
            if not self.step3_signin_flow(email): return None
            if not self.step4_signup_flow(email): return None
            if not self.step5_get_tes_token(): return None
            if not self.step6_profile_load(): return None
            
            # Step 7: 使用混合方案建立 TES 信任
            result = await self.step7_send_otp_hybrid(email)
            if not result: return None
            
            # 后续步骤可以继续使用 HTTP 或根据需要混合执行
            self.log("✅ 混合注册流程完成")
            return result
            
        except Exception as e:
            self.log(f"❌ 混合注册失败: {e}")
            return None
