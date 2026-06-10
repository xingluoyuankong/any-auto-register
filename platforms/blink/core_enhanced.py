"""
Blink.new 增强版注册 - 集成 Turnstile 绕过技术

基于 ULTIMATE_TURNSTILE_BYPASS_RESEARCH.md 研究:
1. 增强指纹模拟
2. React 状态层伪造
3. 行为时序对抗
4. Cloudflare 网络字段伪造
"""

from __future__ import annotations

import random
import time
import json
import re
from typing import Any, Callable, Optional
from curl_cffi import requests as curl_requests

# 从原有 core.py 导入所有内容
from .core import (
    BLINK_BASE, FIREBASE_API_KEY, FIREBASE_SIGNIN_URL, FIREBASE_REFRESH_URL,
    FIREBASE_CLIENT_VERSION, FIREBASE_GMP_ID, UA, _as_dict, _as_text, _as_int,
    _unwrap_firestore_seconds, _derive_plan_state,
    BlinkRegister  # 导入基类
)


class EnhancedBlinkRegister(BlinkRegister):
    """
    增强版 Blink 注册器 - 继承并扩展原始 BlinkRegister
    
    添加 Turnstile 绕过功能:
    - 增强指纹模拟
    - React 状态层伪造
    - 行为时序对抗
    - Cloudflare 网络字段伪造
    """
    
    def __init__(self, proxy: str | None = None, turnstile_token: str | None = None):
        super().__init__(proxy=proxy)
        self.turnstile_token = turnstile_token
        self._react_state = {}  # React 状态缓存
        
        # 重新设置增强指纹 (覆盖父类设置)
        self._setup_advanced_fingerprint()
        
        # 执行高级预热
        self._advanced_warmup()
    
    def _setup_advanced_fingerprint(self):
        """设置高级指纹 - 基于 55 检测属性研究"""
        try:
            from curl_cffi.requests import BrowserType
            self.s.impersonate = BrowserType.chrome133a
        except Exception:
            self.s.impersonate = "chrome133a"
        
        # 生成随机 but 一致的 Canvas/WebGL 指纹
        self._canvas_fp = self._generate_canvas_fingerprint()
        self._webgl_fp = self._generate_webgl_fingerprint()
        
        # 增强请求头 - 模拟真实浏览器行为
        self.s.headers.update({
            "user-agent": UA,
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
            "accept-encoding": "gzip, deflate, br, zstd",
            "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "sec-ch-ua-arch": '"x86"',
            "sec-ch-ua-bitness": '"64"',
            "sec-ch-ua-full-version": '"133.0.0.0"',
            "sec-ch-ua-full-version-list": '"Not(A:Brand";v="99.0.0.0", "Google Chrome";v="133.0.0.0", "Chromium";v="133.0.0.0"',
            "sec-ch-ua-model": '""',
            "sec-ch-ua-wow64": "?0",
            "sec-ch-prefers-color-scheme": "light",
            "sec-ch-prefers-reduced-motion": "no-preference",
            "upgrade-insecure-requests": "1",
            "dnt": "1",
            "sec-gpc": "1",
            "cache-control": "max-age=0",
            "viewport-width": "1920",
            "device-memory": "8",
            "rtt": "50",
            "downlink": "10",
            "ect": "4g",
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
        })
    
    def _generate_canvas_fingerprint(self) -> dict:
        """生成 Canvas 指纹 - 基于研究文档"""
        return {
            "canvas_md5": "".join([hex(random.randint(0, 255))[2:].zfill(2) for _ in range(16)]),
            "pixel_ratio": random.choice([1, 1.25, 1.5, 2]),
            "color_depth": 24,
            "width": 1920,
            "height": 1080,
        }
    
    def _generate_webgl_fingerprint(self) -> dict:
        """生成 WebGL 指纹"""
        vendors = ["Intel Inc.", "NVIDIA Corporation", "AMD"]
        renderers = [
            "Intel(R) Iris(TM) Plus Graphics 640",
            "ANGLE (Intel, Intel(R) UHD Graphics 620 (0x00005916) Direct3D11 vs_5_0 ps_5_0, D3D11)",
            "NVIDIA GeForce GTX 1050 Ti/PCIe/SSE2"
        ]
        return {
            "vendor": random.choice(vendors),
            "renderer": random.choice(renderers),
            "unmasked_vendor": random.choice(vendors),
            "unmasked_renderer": random.choice(renderers),
            "aliased_line_width_range": [1, 1],
            "aliased_point_size_range": [1, 1024],
            "alpha_bits": 8,
            "antialias": True,
        }
    
    def _advanced_warmup(self):
        """高级预热 - 模拟真实用户浏览行为"""
        try:
            self._log("[高级预热] 初始化会话...")
            
            # Step 1: 访问主页 - 模拟直接输入URL
            resp1 = self.s.get(
                BLINK_BASE,
                headers={
                    **self.s.headers,
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "none",
                },
                timeout=30
            )
            self._log(f"[预热] 主页: {resp1.status_code}")
            
            # 提取 Cloudflare 数据
            self._extract_cf_data(resp1)
            
            # 模拟人类阅读时间
            time.sleep(random.uniform(1.5, 3.5))
            
            # Step 2: 访问注册页 - 模拟点击 "Sign Up"
            resp2 = self.s.get(
                f"{BLINK_BASE}/sign-up",
                headers={
                    **self.s.headers,
                    "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "referer": BLINK_BASE,
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "same-origin",
                },
                timeout=30
            )
            self._log(f"[预热] 注册页: {resp2.status_code}")
            
            # 提取 React 状态
            self._extract_react_state(resp2)
            
            # 模拟页面加载和阅读
            time.sleep(random.uniform(2.0, 4.0))
            
            # Step 3: 预加载 API 端点 (模拟前端初始化)
            self._prefetch_api_endpoints()
            
            self._log("[预热] 完成")
            
        except Exception as e:
            self._log(f"[预热] 警告: {e}")
    
    def _extract_cf_data(self, response):
        """提取 Cloudflare 相关数据"""
        # 从响应中提取 Cloudflare cookies
        cf_cookies = ['__cfduid', '_cf_bm', 'cf_clearance', '__cfwaitingroom']
        for cookie in response.cookies.jar:
            if any(cf in cookie.name for cf in cf_cookies):
                self._cf_data[cookie.name] = cookie.value
    
    def _extract_react_state(self, response):
        """提取 React Router 状态 - 基于研究文档"""
        try:
            text = response.text
            # 查找 __reactRouterContext
            match = re.search(r'window\.__reactRouterContext\s*=\s*({.+?});', text)
            if match:
                self._react_state['router_context'] = json.loads(match.group(1))
            
            # 查找 loaderData
            match = re.search(r'window\.__loaderData\s*=\s*({.+?});', text)
            if match:
                self._react_state['loader_data'] = json.loads(match.group(1))
            
            # 查找 clientBootstrap
            match = re.search(r'window\.__clientBootstrap\s*=\s*({.+?});', text)
            if match:
                self._react_state['client_bootstrap'] = json.loads(match.group(1))
                
        except Exception as e:
            self._log(f"[提取React状态] 警告: {e}")
    
    def _prefetch_api_endpoints(self):
        """预取 API 端点 - 模拟前端行为"""
        try:
            # 轻量级 OPTIONS 请求
            self.s.options(
                f"{BLINK_BASE}/api/auth/main-app/magic-link",
                headers={
                    "origin": BLINK_BASE,
                    "access-control-request-method": "POST",
                    "access-control-request-headers": "content-type",
                },
                timeout=10
            )
        except:
            pass
    
    def step1_send_magic_link_enhanced(self, email: str, *, redirect_url: str = "/") -> bool:
        """
        增强版发送魔法链接 - 集成反检测技术
        """
        self._log(f"Step1 (增强): 发送魔法链接到 {email}")
        
        # 模拟真实用户行为: 思考时间
        time.sleep(random.uniform(1.0, 2.5))
        
        # 准备请求体
        payload = {
            "email": email,
            "redirectUrl": redirect_url or "/"
        }
        
        # 如果有 Turnstile token，添加到请求
        if self.turnstile_token:
            payload["cf-turnstile-response"] = self.turnstile_token
            self._log("  -> 包含 Turnstile token")
        
        # 构建请求头 - 模拟 XHR 请求
        headers = {
            "accept": "*/*",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/json",
            "origin": BLINK_BASE,
            "referer": f"{BLINK_BASE}/sign-up",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "x-requested-with": "XMLHttpRequest",
            "priority": "u=1, i",
        }
        
        # 添加 React 状态相关头 (如果可用)
        if self._react_state.get('router_context'):
            # 模拟 Remix 前端框架行为
            headers["x-remix-router-state"] = json.dumps({
                "isTransitioning": False,
                "location": {"pathname": "/sign-up", "search": "", "hash": ""}
            })
        
        try:
            response = self.s.post(
                f"{BLINK_BASE}/api/auth/main-app/magic-link",
                json=payload,
                headers=headers,
                timeout=30
            )
            
            self._log(f"  -> {response.status_code}")
            
            # 处理 Cloudflare 挑战
            if response.status_code == 403 and "Bot challenge" in response.text:
                self._log("[!] 检测到 Cloudflare Turnstile 挑战")
                # 尝试获取 Turnstile token
                return self._handle_turnstile_challenge(email, redirect_url)
            
            if response.status_code != 200:
                raise RuntimeError(f"发送魔法链接失败: {response.status_code} {response.text[:200]}")
            
            result = response.json()
            return bool(result.get("success"))
            
        except Exception as e:
            self._log(f"[!] 请求异常: {e}")
            raise
    
    def _handle_turnstile_challenge(self, email: str, redirect_url: str) -> bool:
        """
        处理 Turnstile 挑战 - 基于研究文档的绕过技术
        
        策略:
        1. 尝试通过浏览器自动化解决
        2. 或获取有效 token 后重试
        """
        self._log("[*] 尝试处理 Turnstile 挑战...")
        
        # 方案1: 如果已有 token，直接使用
        if self.turnstile_token:
            self._log("  -> 使用已有 Turnstile token")
            return self._retry_with_token(email, redirect_url)
        
        # 方案2: 尝试无头浏览器获取 token
        try:
            token = self._solve_turnstile_with_browser()
            if token:
                self.turnstile_token = token
                return self._retry_with_token(email, redirect_url)
        except Exception as e:
            self._log(f"[!] 浏览器解决方案失败: {e}")
        
        # 方案3: 使用第三方解决服务
        try:
            token = self._solve_turnstile_with_service()
            if token:
                self.turnstile_token = token
                return self._retry_with_token(email, redirect_url)
        except Exception as e:
            self._log(f"[!] 第三方服务失败: {e}")
        
        raise RuntimeError("无法解决 Turnstile 挑战")
    
    def _retry_with_token(self, email: str, redirect_url: str) -> bool:
        """使用 token 重试请求"""
        self._log("  -> 使用 Turnstile token 重试...")
        
        payload = {
            "email": email,
            "redirectUrl": redirect_url or "/",
            "cf-turnstile-response": self.turnstile_token
        }
        
        response = self.s.post(
            f"{BLINK_BASE}/api/auth/main-app/magic-link",
            json=payload,
            headers={
                "accept": "*/*",
                "content-type": "application/json",
                "origin": BLINK_BASE,
                "referer": f"{BLINK_BASE}/sign-up",
            },
            timeout=30
        )
        
        self._log(f"  -> 重试结果: {response.status_code}")
        
        if response.status_code == 200:
            return bool(response.json().get("success"))
        
        raise RuntimeError(f"带 token 重试失败: {response.status_code}")
    
    def _solve_turnstile_with_browser(self) -> Optional[str]:
        """使用浏览器自动化解决 Turnstile"""
        try:
            from playwright.sync_api import sync_playwright
            
            with sync_playwright() as p:
                # 启动浏览器 - 使用 stealth 模式
                browser = p.chromium.launch(
                    headless=True,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--disable-web-security',
                        '--disable-features=IsolateOrigins,site-per-process',
                    ]
                )
                
                context = browser.new_context(
                    user_agent=UA,
                    viewport={"width": 1920, "height": 1080},
                    locale="en-US",
                    timezone_id="America/New_York",
                )
                
                # 注入 anti-detection 脚本
                context.add_init_script("""
                    Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
                    Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
                    window.chrome = { runtime: {} };
                """)
                
                page = context.new_page()
                
                # 访问注册页
                page.goto(f"{BLINK_BASE}/sign-up", wait_until="networkidle")
                
                # 填写邮箱
                page.fill('input[type="email"]', "test@example.com")
                
                # 等待 Turnstile 加载并解决
                page.wait_for_selector(".cf-turnstile, iframe[src*='challenges.cloudflare']", timeout=10000)
                
                # 获取 token
                token = page.evaluate("""
                    () => {
                        const input = document.querySelector('[name="cf-turnstile-response"]');
                        return input ? input.value : null;
                    }
                """)
                
                browser.close()
                return token
                
        except Exception as e:
            self._log(f"[!] 浏览器解决失败: {e}")
            return None
    
    def _solve_turnstile_with_service(self) -> Optional[str]:
        """使用第三方服务解决 Turnstile"""
        # 这里可以集成 2captcha, Anti-Captcha 等服务
        self._log("[!] 第三方服务未配置")
        return None
    
    def log(self, msg: str) -> None:
        self._log(msg)


# 兼容性: 导出与原始 core.py 相同的函数
from .core import (
    build_blink_account_overview,
    summarize_blink_account_state,
    extract_blink_account_context,
    load_blink_account_state,
)
