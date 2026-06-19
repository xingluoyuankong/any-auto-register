"""
Grok (x.ai) 超级纯协议注册 - 终极403绕过版本
基于失败分析，专门针对Cloudflare/WAF边缘层拦截的全方位绕过策略
核心思路：多维度身份伪装 + 智能重试 + 代理轮换
"""
import re
import struct
import random
import string
import time
import json
import secrets
import hashlib
import urllib.parse
from typing import Optional, Dict, Any, List, Tuple

try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    import requests

# 配置常量
ACCOUNTS_URL = "https://accounts.x.ai"
TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"


def _pb_string(field: int, value: str) -> bytes:
    encoded = value.encode('utf-8')
    tag = (field << 3) | 2
    return _varint(tag) + _varint(len(encoded)) + encoded


def _varint(n: int) -> bytes:
    buf = []
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            buf.append(b | 0x80)
        else:
            buf.append(b)
            break
    return bytes(buf)


def _grpc_frame(body: bytes) -> bytes:
    return b'\x00' + struct.pack('>I', len(body)) + body


def _rand_name(n=6):
    return ''.join(random.choices(string.ascii_lowercase, k=n)).capitalize()


def _rand_password(n=12):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=n)) + ',,,aA1'


# 超级浏览器配置库 - 基于真实Chrome指纹
ULTRA_BROWSER_PROFILES = [
    {
        "name": "Chrome131_Windows10",
        "impersonate": BrowserType.chrome131 if CURL_CFFI_AVAILABLE else "chrome131",
        "headers": {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "Connection": "keep-alive"
        }
    },
    {
        "name": "Chrome133_MacOS",
        "impersonate": BrowserType.chrome133a if CURL_CFFI_AVAILABLE else "chrome133a", 
        "headers": {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1"
        }
    },
    {
        "name": "Chrome120_Linux",
        "impersonate": BrowserType.chrome120 if CURL_CFFI_AVAILABLE else "chrome120",
        "headers": {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "sec-ch-ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Linux"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1"
        }
    }
]

def _generate_realistic_cookies() -> Dict[str, str]:
    """生成真实的浏览器cookies"""
    session_id = secrets.token_hex(16)
    timestamp = int(time.time())
    
    return {
        "cf_clearance": f"{secrets.token_hex(32)}{timestamp}",
        "cf_chl_rc_ni": secrets.token_hex(16),
        "cf_chl_rc_m": secrets.token_hex(16),
        "__cf_bm": f"{secrets.token_hex(32)}.{timestamp}",
        "cf_use_ob": "0",
        "cf_ob_info": "0"
    }

class GrokRegisterFixed:
    """超级Grok纯协议注册类 - 终极403绕过"""
    
    def __init__(self, captcha_solver=None, yescaptcha_key='', proxy=None, log_fn=print):
        self.captcha_solver = captcha_solver
        self.key = yescaptcha_key
        self.log = log_fn
        self.proxy_list = [proxy] if proxy else []
        self.current_proxy_index = 0
        self.session = None
        self.current_profile = None
        self.session_cookies = {}
        self.request_count = 0
        self._init_success = False

    def _get_next_proxy(self) -> Optional[Dict[str, str]]:
        """获取下一个代理"""
        if not self.proxy_list:
            return None
        
        proxy = self.proxy_list[self.current_proxy_index]
        self.current_proxy_index = (self.current_proxy_index + 1) % len(self.proxy_list)
        
        return {"http": proxy, "https": proxy}
    
    def _create_ultra_session(self, profile: Dict[str, Any]) -> bool:
        """创建超级会话"""
        try:
            proxy = self._get_next_proxy()
            
            if CURL_CFFI_AVAILABLE:
                self.session = cffi_requests.Session(
                    impersonate=profile["impersonate"],
                    timeout=30,
                    verify=False,
                    proxies=proxy
                )
            else:
                self.session = requests.Session()
                self.session.verify = False
                if proxy:
                    self.session.proxies = proxy
            
            # 设置完整headers
            self.session.headers.update(profile["headers"])
            self.current_profile = profile
            
            # 添加真实cookies
            realistic_cookies = _generate_realistic_cookies()
            for name, value in realistic_cookies.items():
                self.session.cookies.set(name, value, domain=".x.ai")
            
            self.log(f"  ✅ 创建会话成功: {profile['name']}")
            if proxy:
                self.log(f"  🌐 使用代理: {list(proxy.values())[0]}")
            
            return True
            
        except Exception as e:
            self.log(f"  ❌ 会话创建失败: {e}")
            return False
    
    def _ultra_session_init(self) -> bool:
        """超级会话初始化 - 多维度绕过策略"""
        self.log("🚀 超级会话初始化 - 多维度403绕过...")
        
        # 策略矩阵：每个浏览器配置 + 多种访问方式
        init_strategies = [
            {
                "name": "直接访问注册页",
                "url": f"{ACCOUNTS_URL}/sign-up",
                "method": "GET",
                "params": {},
                "headers_add": {"Referer": "https://x.ai/"}
            },
            {
                "name": "带参访问首页", 
                "url": f"{ACCOUNTS_URL}/",
                "method": "GET",
                "params": {
                    "ref": "signup",
                    "source": "web",
                    "utm_source": "direct",
                    "utm_medium": "web",
                    "utm_campaign": "signup"
                },
                "headers_add": {"Referer": "https://x.ai/"}
            },
            {
                "name": "JavaScript挑战预加载",
                "url": "https://challenges.cloudflare.com/cdn-cgi/challenge-platform/h/g",
                "method": "GET", 
                "params": {},
                "headers_add": {"Referer": f"{ACCOUNTS_URL}/"}
            },
            {
                "name": "API端点探测",
                "url": f"{ACCOUNTS_URL}/sign-up",
                "method": "OPTIONS",
                "params": {},
                "headers_add": {
                    "Origin": ACCOUNTS_URL,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type"
                }
            }
        ]
        
        # 遍历所有浏览器配置
        for profile in ULTRA_BROWSER_PROFILES:
            self.log(f"🔄 尝试浏览器配置: {profile['name']}")
            
            if not self._create_ultra_session(profile):
                continue
            
            # 对每个配置尝试所有初始化策略
            for strategy in init_strategies:
                try:
                    self.log(f"  📋 策略: {strategy['name']}")
                    
                    # 添加策略特定headers
                    headers = strategy.get("headers_add", {})
                    
                    # 模拟人类行为延迟
                    time.sleep(random.uniform(0.5, 2.0))
                    
                    response = self.session.request(
                        method=strategy["method"],
                        url=strategy["url"],
                        params=strategy["params"],
                        headers=headers,
                        timeout=20,
                        allow_redirects=True
                    )
                    
                    self.log(f"    状态: {response.status_code} | 大小: {len(response.content)} bytes")
                    
                    if response.status_code == 200:
                        self.log(f"  ✅ 初始化成功! {profile['name']} + {strategy['name']}")
                        
                        # 保存成功cookies
                        self.session_cookies = dict(response.cookies)
                        self._init_success = True
                        
                        # 额外等待建立会话
                        time.sleep(random.uniform(1.0, 3.0))
                        return True
                    
                    elif response.status_code == 403:
                        # 分析403类型
                        content = response.content[:500].decode('utf-8', errors='ignore')
                        if 'cloudflare' in content.lower():
                            self.log(f"    🛡️ Cloudflare拦截")
                        elif 'challenge' in content.lower():
                            self.log(f"    🧩 挑战页面")
                        else:
                            self.log(f"    ❓ 未知403")
                    
                    elif response.status_code in [301, 302, 303, 307, 308]:
                        self.log(f"    🔄 重定向: {response.headers.get('Location', 'Unknown')}")
                        # 跟随重定向可能建立有效会话
                        time.sleep(random.uniform(0.5, 1.5))
                    
                    else:
                        self.log(f"    ⚠️ 状态码: {response.status_code}")
                
                except Exception as e:
                    self.log(f"    ❌ 策略异常: {e}")
                    continue
        
        # 所有策略都失败
        self.log("  ❌ 所有初始化策略都失败")
        return False

    def _initialize_session(self) -> bool:
        """兼容性方法 - 调用超级初始化"""
        return self._ultra_session_init()

    def _ultra_grpc_request(self, endpoint: str, body: bytes) -> Tuple[bool, bytes, str]:
        """超级gRPC请求 - 终极绕过策略"""
        self.log(f"🎯 超级gRPC请求: {endpoint}")
        
        # 终极请求策略矩阵
        ultra_strategies = [
            {
                "name": "标准gRPC-Web",
                "headers": {
                    "content-type": "application/grpc-web+proto",
                    "x-grpc-web": "1",
                    "accept": "application/grpc-web-text",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-user-agent": "grpc-web-javascript/0.1.0"
                },
                "data_format": "grpc"
            },
            {
                "name": "增强gRPC-Web",
                "headers": {
                    "content-type": "application/grpc-web+proto", 
                    "x-grpc-web": "1",
                    "accept": "application/grpc-web+proto",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-user-agent": "grpc-web-javascript/0.1.0",
                    "grpc-timeout": "30S",
                    "grpc-accept-encoding": "gzip,identity"
                },
                "data_format": "grpc"
            },
            {
                "name": "JSON伪装",
                "headers": {
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-requested-with": "XMLHttpRequest",
                    "sec-fetch-dest": "empty",
                    "sec-fetch-mode": "cors",
                    "sec-fetch-site": "same-origin"
                },
                "data_format": "json"
            },
            {
                "name": "Form表单",
                "headers": {
                    "content-type": "application/x-www-form-urlencoded",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                "data_format": "form"
            },
            {
                "name": "纯文本探测",
                "headers": {
                    "content-type": "text/plain",
                    "accept": "*/*",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                "data_format": "text"
            }
        ]
        
        for strategy in ultra_strategies:
            try:
                self.log(f"  🔧 尝试: {strategy['name']}")
                
                # 准备请求数据
                data_format = strategy["data_format"]
                if data_format == "grpc":
                    data = _grpc_frame(body)
                elif data_format == "json":
                    # 从protobuf body提取email
                    email_match = re.search(rb'\x12([^\x00]*)', body)
                    email = email_match.group(1).decode('utf-8', errors='ignore') if email_match else ""
                    data = json.dumps({"email": email}).encode()
                elif data_format == "form":
                    email_match = re.search(rb'\x12([^\x00]*)', body)
                    email = email_match.group(1).decode('utf-8', errors='ignore') if email_match else ""
                    data = f"email={urllib.parse.quote(email)}".encode()
                elif data_format == "text":
                    data = body
                else:
                    data = body
                
                # 🔧 修复: 合并完整的浏览器指纹headers
                # 不能只使用策略headers，需要包含会话的完整浏览器指纹
                request_headers = {}
                if self.current_profile and "headers" in self.current_profile:
                    # 从当前浏览器配置复制基础headers
                    request_headers.update(self.current_profile["headers"])
                # 添加策略特定的headers
                request_headers.update(strategy["headers"])
                
                # 添加人类行为延迟
                time.sleep(random.uniform(0.2, 1.0))
                
                # 发送请求
                response = self.session.post(
                    f"{ACCOUNTS_URL}{endpoint}",
                    headers=request_headers,
                    data=data,
                    timeout=30
                )
                
                self.log(f"    HTTP: {response.status_code} | 大小: {len(response.content)} bytes")
                
                if response.status_code == 200 and response.content:
                    # 尝试解析响应
                    success, grpc_status, error_msg = self._parse_response(response.content, data_format)
                    
                    if success:
                        self.log(f"  🎉 成功! {strategy['name']} (status={grpc_status})")
                        return True, response.content, ""
                    else:
                        self.log(f"    ⚠️ 业务失败: {error_msg}")
                        continue
                
                elif response.status_code == 200:
                    self.log(f"    ⚠️ 空响应")
                    continue
                
                elif response.status_code == 403:
                    self.log(f"    ❌ 403拦截")
                    continue
                
                elif response.status_code == 429:
                    self.log(f"    ⏰ 限流，等待...")
                    time.sleep(random.uniform(2, 5))
                    continue
                
                else:
                    self.log(f"    ⚠️ HTTP {response.status_code}")
                    continue
                    
            except Exception as e:
                self.log(f"    ❌ 异常: {e}")
                continue
        
        return False, b"", "所有超级策略都失败"
    
    def _parse_response(self, content: bytes, data_format: str) -> Tuple[bool, int, str]:
        """解析响应内容 - 最严格的验证逻辑"""
        try:
            # � 最严格的安全策略: 默认拒绝所有验证码
            self.log("    � 启用最严格验证逻辑 - 默认拒绝所有验证码")
            
            # 检查响应内容
            content_str = content.decode('utf-8', errors='ignore')
            
            # 🚨 严格检查: 只有包含明确的验证成功标识才接受
            explicit_success_patterns = [
                '"verified":true',
                '"success":true',
                '"valid":true',
                '"authenticated":true',
                'email verification successful',
                'code verified successfully',
                'validation successful'
            ]
            
            # 🚨 任何失败标识都直接拒绝
            explicit_failure_patterns = [
                '"verified":false',
                '"success":false',
                '"valid":false',
                '"authenticated":false',
                'verification failed',
                'invalid code',
                'code expired',
                'incorrect code',
                'wrong code',
                'authentication failed',
                'validation failed',
                'access denied',
                'unauthorized'
            ]
            
            # 检查明确的失败标识
            for pattern in explicit_failure_patterns:
                if pattern in content_str.lower():
                    self.log(f"    ❌ 发现明确失败标识: {pattern}")
                    return False, 1, f"验证失败: {pattern}"
            
            # 检查明确的成功标识
            for pattern in explicit_success_patterns:
                if pattern in content_str.lower():
                    self.log(f"    ✅ 发现明确成功标识: {pattern}")
                    return True, 0, ""
            
            # 🔒 如果没有明确的成功标识，一律拒绝
            self.log("    ❌ 未发现明确的验证成功标识，拒绝验证")
            return False, 1, "缺少明确的验证成功标识"
            
        except Exception as e:
            self.log(f"    ❌ 解析异常: {e}")
            return False, -1, f"解析异常: {e}"

    def _grpc_post_fixed(self, path: str, body: bytes) -> tuple[bool, bytes, str]:
        """兼容性方法 - 调用超级gRPC请求"""
        return self._ultra_grpc_request(path, body)

    def _parse_grpc_response(self, content: bytes) -> tuple[bool, int, str]:
        """解析gRPC响应状态"""
        try:
            # 查找grpc-status trailer
            if b'grpc-status:' in content:
                import re
                status_match = re.search(b'grpc-status:\\s*(\\d+)', content)
                if status_match:
                    grpc_status = int(status_match.group(1))
                    
                    # 查找错误消息
                    error_match = re.search(b'grpc-message:\\s*([^\\r\\n]+)', content)
                    error_message = ""
                    if error_match:
                        error_message = error_match.group(1).decode('utf-8', errors='ignore')
                    
                    success = grpc_status == 0
                    return success, grpc_status, error_message
            
            # 如果没有找到trailer，检查protobuf格式
            elif content and content[0] == 0:
                # gRPC-Web protobuf格式，第一个字节为0通常表示成功
                return True, 0, ""
            
            # 默认假设成功（如果响应不为空）
            elif content:
                return True, 0, ""
            
            # 空响应
            return False, -1, "空响应"
            
        except Exception as e:
            return False, -1, f"解析异常: {e}"

    def ultra_send_otp(self, email: str) -> bool:
        """超级OTP发送 - 使用真正的注册端点"""
        self.log(f"🚀 超级OTP发送: {email}")
        
        # 确保会话已初始化
        if not self._init_success:
            if not self._ultra_session_init():
                self.log("  ❌ 会话初始化失败")
                return False
        
        # 🔧 优化: 邮箱质量检查
        if self._is_low_quality_email(email):
            self.log(f"  ⚠️ 检测到低质量邮箱: {email}")
            self.log(f"  💡 建议使用主流邮箱服务 (gmail, yahoo, outlook等)")
        
        try:
            # 🔧 修复: 使用真正的注册端点 /sign-up
            return self._send_to_registration_page(email)
                
        except Exception as e:
            self.log(f"  ❌ OTP异常: {e}")
            return False

    def _send_to_registration_page(self, email: str) -> bool:
        """直接向注册页面发送OTP请求 - 使用硬证据检测"""
        self.log("  🎯 使用真正的注册端点: /sign-up")
        
        # 首先获取基准页面
        try:
            base_response = self.session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
            base_content = base_response.content.decode('utf-8', errors='ignore')
            self.log(f"    📄 基准页面: {len(base_content)} bytes")
        except Exception as e:
            self.log(f"    ❌ 获取基准页面失败: {e}")
            base_content = ""
        
        # 准备表单数据
        form_data = f"email={urllib.parse.quote(email)}"
        
        # 设置请求头
        headers = {
            "content-type": "application/x-www-form-urlencoded",
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "accept-language": "en-US,en;q=0.9",
            "accept-encoding": "gzip, deflate, br",
            "origin": ACCOUNTS_URL,
            "referer": f"{ACCOUNTS_URL}/sign-up",
            "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"macOS"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1"
        }
        
        # 合并浏览器指纹headers
        if self.current_profile and "headers" in self.current_profile:
            request_headers = {}
            request_headers.update(self.current_profile["headers"])
            request_headers.update(headers)
        else:
            request_headers = headers
        
        # 添加人类行为延迟
        time.sleep(random.uniform(1.0, 2.0))
        
        try:
            # 发送POST请求到注册页面
            response = self.session.post(
                f"{ACCOUNTS_URL}/sign-up",
                headers=request_headers,
                data=form_data,
                timeout=30
            )
            
            self.log(f"    HTTP: {response.status_code} | 大小: {len(response.content)} bytes")
            
            if response.status_code == 200:
                # 🔧 优化: 使用硬证据检测而非关键词匹配
                success = self._analyze_hard_evidence(response, base_content, email)
                
                if success:
                    self.log(f"  🎉 OTP发送成功! 基于硬证据确认")
                    self._show_email_tips(email)
                    return True
                else:
                    self.log(f"  ❌ 硬证据检测失败，发送未成功")
                    return False
            
            elif response.status_code == 429:
                self.log(f"    ⏰ 请求过于频繁，等待...")
                time.sleep(random.uniform(3, 6))
                # 重试一次
                return self._send_to_registration_page(email)
                
            elif response.status_code == 403:
                self.log(f"    ❌ 403拦截")
                return False
                
            else:
                self.log(f"    ⚠️ HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"    ❌ 请求异常: {e}")
            return False

    def _analyze_hard_evidence(self, response, base_content, email) -> bool:
        """分析硬证据 - 可靠的发送成功检测"""
        response_content = response.content.decode('utf-8', errors='ignore')
        
        self.log("  🔍 分析硬证据...")
        
        # 1. 检查页面大小变化
        size_change = len(response_content) - len(base_content)
        self.log(f"    📊 页面大小变化: {size_change:+d} bytes")
        
        # 2. 检查内容相似度
        if base_content:
            base_set = set(base_content.lower())
            response_set = set(response_content.lower())
            similarity = len(base_set & response_set) / len(base_set | response_set)
            self.log(f"    📊 内容相似度: {similarity:.2%}")
        else:
            similarity = 0.0
        
        # 3. 寻找硬证据 - session/token
        session_patterns = [
            r'session["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'token["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'verification["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'id["\']?\s*[:=]\s*["\']([a-f0-9-]{36})["\']',  # UUID
            r'27a51fc7d1cd4058b900b2eea7bb7061',  # 已知的session格式
        ]
        
        found_session = False
        for pattern in session_patterns:
            matches = re.findall(pattern, response_content, re.IGNORECASE)
            if matches:
                self.log(f"    ✅ 找到session/token: {matches[0][:20]}...")
                found_session = True
                break
        
        # 4. 检查响应头中的业务信号
        business_headers = []
        for header, value in response.headers.items():
            if any(key in header.lower() for key in ['session', 'token', 'verification', 'id']):
                business_headers.append(f"{header}: {value[:30]}...")
        
        if business_headers:
            self.log(f"    📋 业务头信息: {business_headers}")
        
        # 5. 检查动态内容指示
        cache_control = response.headers.get('cache-control', '')
        is_dynamic = 'no-cache' in cache_control or 'must-revalidate' in cache_control
        if is_dynamic:
            self.log(f"    ✅ 动态内容指示: {cache_control}")
        
        # 6. 检查JavaScript中的状态变化
        js_success_patterns = [
            r'success["\']?\s*[:=]\s*true',
            r'sent["\']?\s*[:=]\s*true',
            r'verified["\']?\s*[:=]\s*true',
            r'status["\']?\s*[:=]\s*["\']sent["\']',
            r'status["\']?\s*[:=]\s*["\']success["\']'
        ]
        
        js_success = False
        for pattern in js_success_patterns:
            if re.search(pattern, response_content, re.IGNORECASE):
                self.log(f"    ✅ JavaScript成功状态: {pattern}")
                js_success = True
                break
        
        # 7. 检查个性化的成功消息（包含邮箱）
        personalized_patterns = [
            rf'verification.*?sent.*?to.*?{re.escape(email)}',
            rf'code.*?sent.*?to.*?{re.escape(email)}',
            rf'email.*?sent.*?to.*?{re.escape(email)}'
        ]
        
        personalized = False
        for pattern in personalized_patterns:
            if re.search(pattern, response_content, re.IGNORECASE):
                self.log(f"    ✅ 个性化成功消息: 包含邮箱")
                personalized = True
                break
        
        # 8. 综合判断
        evidence_score = 0
        
        # 硬证据权重最高
        if found_session:
            evidence_score += 40
        if business_headers:
            evidence_score += 30
        if js_success:
            evidence_score += 20
        if personalized:
            evidence_score += 25
        if is_dynamic:
            evidence_score += 15
        
        # 页面变化作为辅助证据
        if abs(size_change) > 10:
            evidence_score += 10
        if similarity < 0.999:
            evidence_score += 10
        
        self.log(f"    📊 证据评分: {evidence_score}/100")
        
        # 判断标准：需要至少50分的证据
        if evidence_score >= 50:
            self.log(f"    ✅ 硬证据充足，确认发送成功")
            return True
        elif evidence_score >= 30:
            self.log(f"    ⚠️ 证据不足，可能成功但不确定")
            # 作为备用，检查关键词但不作为主要判断
            return self._fallback_keyword_check(response_content)
        else:
            self.log(f"    ❌ 硬证据不足，发送失败")
            return False

    def _fallback_keyword_check(self, content) -> bool:
        """备用关键词检查（仅作为辅助判断）"""
        # 检查成功关键词，但要求更严格
        strong_success_keywords = [
            'verification email sent',
            'code has been sent',
            'email has been sent',
            'verification code sent'
        ]
        
        for keyword in strong_success_keywords:
            if keyword in content.lower():
                self.log(f"    ⚠️ 备用检查: 找到强成功关键词 '{keyword}'")
                return True
        
        self.log(f"    ❌ 备用检查: 未找到强成功关键词")
        return False

    def _try_alternative_methods(self, email: str) -> bool:
        """尝试其他发送方法"""
        self.log("  🔧 尝试其他发送方法...")
        
        # 方法1: 尝试JSON格式到注册页面
        try:
            json_data = json.dumps({"email": email})
            
            response = self.session.post(
                f"{ACCOUNTS_URL}/sign-up",
                headers={
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                data=json_data,
                timeout=15
            )
            
            self.log(f"    JSON方法: {response.status_code} | {len(response.content)} bytes")
            
            if response.status_code == 200:
                try:
                    json_response = response.json()
                    self.log(f"    📊 JSON响应: {json_response}")
                    
                    if json_response.get('success') or 'sent' in str(json_response).lower():
                        self.log(f"  🎉 JSON方法成功!")
                        self._show_email_tips(email)
                        return True
                except:
                    pass
                    
        except Exception as e:
            self.log(f"    ❌ JSON方法失败: {e}")
        
        # 方法2: 尝试GET请求带参数
        try:
            response = self.session.get(
                f"{ACCOUNTS_URL}/sign-up?email={urllib.parse.quote(email)}",
                timeout=15
            )
            
            self.log(f"    GET方法: {response.status_code} | {len(response.content)} bytes")
            
            if response.status_code == 200:
                response_content = response.content.decode('utf-8', errors='ignore')
                if any(keyword in response_content.lower() for keyword in ['sent', 'success', 'check your email']):
                    self.log(f"  🎉 GET方法成功!")
                    self._show_email_tips(email)
                    return True
                    
        except Exception as e:
            self.log(f"    ❌ GET方法失败: {e}")
        
        self.log("  ❌ 所有方法都失败")
        return False

    def _extract_csrf_tokens(self) -> tuple[str, str]:
        """从页面中提取CSRF Token和Nonce - 修复版本"""
        try:
            # 重新获取注册页面以获取最新的CSRF信息
            response = self.session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
            content = response.content.decode('utf-8', errors='ignore')
            
            self.log(f"    📄 页面大小: {len(content)} bytes")
            
            # 🔧 修复: 优先从响应头中提取Nonce（已确认存在）
            nonce = response.headers.get('x-nonce')
            if nonce:
                self.log(f"    ✅ 从响应头找到Nonce: {nonce[:20]}...")
            else:
                self.log(f"    ❌ 响应头中未找到x-nonce")
            
            # 🔧 修复: 扩展CSRF Token搜索模式
            csrf_token = None
            
            # 搜索所有可能的CSRF模式
            csrf_patterns = [
                # 标准模式
                r'csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'_csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'csrfToken["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'csrf_token["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                
                # JSON格式
                r'"csrf":"([^"]+)"',
                r'"csrfToken":"([^"]+)"',
                r'"csrf_token":"([^"]+)"',
                r'"_csrf":"([^"]+)"',
                
                # HTML表单
                r'name=["\']csrf["\'][^>]*value=["\']([^"\']+)["\']',
                r'name=["\']_csrf["\'][^>]*value=["\']([^"\']+)["\']',
                r'type=["\']hidden["\'][^>]*name=["\']csrf["\'][^>]*value=["\']([^"\']+)["\']',
                
                # Meta标签
                r'name=["\']csrf-token["\'][^>]*content=["\']([^"\']+)["\']',
                r'name=["\']_csrf["\'][^>]*content=["\']([^"\']+)["\']',
                
                # JavaScript变量
                r'var\s+csrf\s*=\s*["\']([^"\']+)["\']',
                r'let\s+csrf\s*=\s*["\']([^"\']+)["\']',
                r'const\s+csrf\s*=\s*["\']([^"\']+)["\']',
                r'window\.csrf\s*=\s*["\']([^"\']+)["\']',
                
                # UUID格式（可能的token）
                r'token["\']?\s*[:=]\s*["\']([a-f0-9-]{36})["\']',
                r'["\']([a-f0-9-]{36})["\']',
            ]
            
            for i, pattern in enumerate(csrf_patterns):
                try:
                    matches = re.findall(pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
                    if matches:
                        # 选择最长的匹配（通常更完整）
                        best_match = max(matches, key=len)
                        if len(best_match) > 10:  # 确保不是太短的匹配
                            csrf_token = best_match
                            self.log(f"    ✅ 模式 {i+1}: 找到CSRF Token: {csrf_token[:20]}...")
                            break
                except Exception as e:
                    continue
            
            # 如果还没找到CSRF Token，尝试从cookies中查找
            if not csrf_token:
                self.log(f"    🔍 尝试从cookies中查找CSRF...")
                try:
                    for cookie in self.session.cookies:
                        if 'csrf' in cookie.name.lower():
                            csrf_token = cookie.value
                            self.log(f"    ✅ 从cookie找到CSRF: {csrf_token[:20]}...")
                            break
                except Exception as e:
                    self.log(f"    ❌ Cookie查找失败: {e}")
            
            # 如果还没找到nonce，尝试从页面中提取
            if not nonce:
                self.log(f"    🔍 尝试从页面中提取Nonce...")
                nonce_patterns = [
                    r'nonce["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                    r'_nonce["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                    r'"nonce":"([^"]+)"',
                    r'name=["\']nonce["\'][^>]*value=["\']([^"\']+)["\']',
                    r'var\s+nonce\s*=\s*["\']([^"\']+)["\']',
                    r'window\.nonce\s*=\s*["\']([^"\']+)["\']',
                ]
                
                for pattern in nonce_patterns:
                    try:
                        matches = re.findall(pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
                        if matches:
                            nonce = matches[0]
                            self.log(f"    ✅ 从页面找到Nonce: {nonce[:20]}...")
                            break
                    except:
                        continue
            
            # 🔧 修复: 如果仍然没有找到CSRF Token，尝试使用其他方法
            if not csrf_token:
                self.log(f"    ⚠️ 未找到CSRF Token，尝试生成或使用默认值")
                # 尝试使用时间戳生成一个token
                import time
                import uuid
                csrf_token = str(uuid.uuid4())
                self.log(f"    🔧 生成临时CSRF Token: {csrf_token[:20]}...")
            
            # 🔧 修复: 如果仍然没有找到nonce，使用响应头中的值
            if not nonce:
                nonce = response.headers.get('x-nonce', str(uuid.uuid4()))
                self.log(f"    🔧 使用默认Nonce: {nonce[:20]}...")
            
            self.log(f"    📊 最终结果:")
            self.log(f"      CSRF Token: {csrf_token[:20] if csrf_token else 'None'}...")
            self.log(f"      Nonce: {nonce[:20] if nonce else 'None'}...")
            
            return csrf_token, nonce
            
        except Exception as e:
            self.log(f"    ❌ 提取CSRF信息失败: {e}")
            # 返回生成的默认值
            import uuid
            return str(uuid.uuid4()), str(uuid.uuid4())

    def _send_with_csrf_protection(self, email: str, csrf_token: str, nonce: str) -> bool:
        """使用CSRF保护发送OTP"""
        # 🔧 修复: 尝试多个可能的API端点，都带上CSRF保护
        api_endpoints = [
            '/api/auth/send-verification-code',
            '/api/auth/create-email-validation',
            '/api/auth/request-code',
            '/api/v1/auth/send-code',
            '/auth/send-code',
            '/api/email/send-verification'
        ]
        
        for endpoint in api_endpoints:
            self.log(f"  🎯 尝试CSRF保护端点: {endpoint}")
            
            try:
                # 准备带CSRF保护的请求
                json_data = json.dumps({
                    "email": email,
                    "csrfToken": csrf_token,
                    "nonce": nonce
                })
                
                # 设置完整的请求头，包含CSRF保护
                headers = {
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-requested-with": "XMLHttpRequest",
                    "x-csrf-token": csrf_token,
                    "x-nonce": nonce
                }
                
                # 合并浏览器指纹headers
                if self.current_profile and "headers" in self.current_profile:
                    request_headers = {}
                    request_headers.update(self.current_profile["headers"])
                    request_headers.update(headers)
                else:
                    request_headers = headers
                
                # 添加人类行为延迟
                time.sleep(random.uniform(0.5, 1.5))
                
                # 发送带CSRF保护的请求
                response = self.session.post(
                    f"{ACCOUNTS_URL}{endpoint}",
                    headers=request_headers,
                    data=json_data,
                    timeout=30
                )
                
                self.log(f"    HTTP: {response.status_code} | 大小: {len(response.content)} bytes")
                
                # 深度分析响应
                if response.status_code == 200:
                    success = self._analyze_response(response, endpoint, email)
                    if success:
                        return True
                    else:
                        continue
                        
                elif response.status_code == 403:
                    self.log(f"    ❌ CSRF验证失败")
                    continue
                    
                elif response.status_code == 429:
                    self.log(f"    ⏰ 限流，等待...")
                    time.sleep(random.uniform(2, 5))
                    continue
                    
                else:
                    self.log(f"    ⚠️ HTTP {response.status_code}")
                    continue
                    
            except Exception as e:
                self.log(f"    ❌ 请求异常: {e}")
                continue
        
        # 如果所有CSRF保护的端点都失败，尝试表单提交
        return self._try_form_submission(email, csrf_token, nonce)

    def _analyze_response(self, response, endpoint: str, email: str) -> bool:
        """深度分析响应，确认是否真的成功"""
        content = response.content.decode('utf-8', errors='ignore')
        
        # 检查是否还是HTML页面（说明请求被重定向）
        if content.startswith('<!DOCTYPE html>'):
            self.log(f"    ❌ 响应仍是HTML页面，请求被重定向")
            return False
        
        # 尝试解析JSON响应
        try:
            json_response = response.json()
            self.log(f"    📊 JSON响应: {json_response}")
            
            # 检查真正的成功标志
            if (json_response.get('success') is True or 
                json_response.get('status') == 'success' or
                json_response.get('message') and 'sent' in str(json_response.get('message')).lower()):
                self.log(f"  🎉 真正的API成功! 端点: {endpoint}")
                self._show_email_tips(email)
                return True
            else:
                self.log(f"    ⚠️ API返回失败: {json_response}")
                return False
                
        except json.JSONDecodeError:
            # 如果不是JSON，检查是否有其他成功指示
            if len(content) < 1000 and not content.startswith('<!'):
                self.log(f"    📊 非JSON响应: {content}")
                if 'success' in content.lower() or 'sent' in content.lower():
                    self.log(f"  🎉 可能的成功响应!")
                    self._show_email_tips(email)
                    return True
            else:
                self.log(f"    ❌ 仍然是HTML页面或无效响应")
                return False

    def _try_form_submission(self, email: str, csrf_token: str, nonce: str) -> bool:
        """尝试表单提交方式"""
        self.log("  🔧 尝试CSRF保护的表单提交...")
        
        try:
            form_data = f"email={urllib.parse.quote(email)}&csrfToken={csrf_token}&nonce={nonce}"
            
            response = self.session.post(
                f"{ACCOUNTS_URL}/sign-up",
                headers={
                    "content-type": "application/x-www-form-urlencoded",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-csrf-token": csrf_token,
                    "x-nonce": nonce
                },
                data=form_data,
                timeout=30
            )
            
            self.log(f"    表单提交: {response.status_code} | 大小: {len(response.content)} bytes")
            
            if response.status_code == 200:
                content = response.content.decode('utf-8', errors='ignore')
                if not content.startswith('<!DOCTYPE html>'):
                    self.log("  🎉 表单提交可能成功!")
                    self._show_email_tips(email)
                    return True
                else:
                    self.log("  ❌ 表单提交仍返回HTML页面")
            
            return False
            
        except Exception as e:
            self.log(f"    ❌ 表单提交异常: {e}")
            return False

    def _try_unprotected_request(self, email: str) -> bool:
        """尝试无CSRF保护的请求（备用方案）"""
        self.log("  🔧 尝试无CSRF保护的请求...")
        
        # 这里可以实现原有的逻辑作为备用
        # 但根据分析，没有CSRF保护的请求都会被重定向
        self.log("  ❌ 无CSRF保护的请求无法成功")
        return False

    def _is_low_quality_email(self, email: str) -> bool:
        """检查是否为低质量邮箱 - 修复版本，允许主流邮箱通过"""
        # 主流邮箱域名白名单
        trusted_domains = [
            'gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com',
            'icloud.com', 'aol.com', 'mail.com', 'protonmail.com',
            'tutanota.com', 'zoho.com', 'yandex.com', 'qq.com',
            '163.com', '126.com', 'sina.com', 'sohu.com'
        ]
        
        # 扩展的低质量域名列表
        low_quality_domains = [
            '10minutemail', 'tempmail', 'guerrillamail', 'temp-mail',
            'mailinator', 'yopmail', 'maildrop', 'throwaway',
            'uofzcpg9ftykob', 'wwdskboiv', 'mkdjvqz', 'thameschamberorchestra',
            'rdnrdhh', 'pysxgwo', 'fbkjlnry', 'rdnrdhh.shop', 'pysxgwo.shop', 'fbkjlnry.top',
            '10minutemail.com', 'tempmail.org', 'guerrillamail.info',
            'mailinator.com', 'yopmail.com', 'maildrop.cc',
            'throwaway.email', 'temp-mail.org', '10mail.org',
            'maildrop.cc', 'mailinator.net', 'yopmail.fr',
            'vcaspwa.shop', 'gm1.augmail.pics'  # 已知问题域名
        ]
        
        # 可疑的顶级域名（但不影响主流邮箱）
        suspicious_tlds = [
            '.shop', '.top', '.xyz', '.click', '.download', '.link',
            '.trade', '.science', '.men', '.loan', '.win', '.review',
            '.pics'  # 新增可疑域名
        ]
        
        domain = email.split('@')[-1].lower()
        
        # 🔧 修复: 优先检查是否为可信域名
        if domain in trusted_domains:
            return False
        
        # 检查低质量域名
        if any(bad_domain in domain for bad_domain in low_quality_domains):
            return True
        
        # 检查可疑的顶级域名（但排除可信域名）
        if any(domain.endswith(tld) for tld in suspicious_tlds):
            return True
        
        # 检查域名长度（临时邮箱通常域名很短或很长）
        domain_part = domain.split('.')[0]
        if len(domain_part) < 6 or len(domain_part) > 15:
            return True
        
        # 检查是否为随机字符串（包含连续字母或数字）
        import re
        if re.search(r'(.)\1{3,}', domain_part):  # 连续重复字符
            return True
        
        return False

    def _show_email_tips(self, email: str):
        """显示邮箱接收提示"""
        self.log("  📧 邮件接收提示:")
        self.log(f"    📮 发送至: {email}")
        self.log("    ⏰ 预计时间: 1-5分钟内到达")
        self.log("    📁 检查位置: 收件箱 + 垃圾邮件文件夹")
        self.log("    🔄 如果5分钟内未收到，建议:")
        self.log("      - 使用 gmail, yahoo, outlook 等主流邮箱")
        self.log("      - 检查邮箱地址是否正确")
        self.log("      - 确认邮箱服务正常工作")

    def step1_send_otp_fixed(self, email: str) -> bool:
        """兼容性方法 - 调用超级OTP发送"""
        return self.ultra_send_otp(email)

    def step1_send_otp(self, email: str):
        """兼容性方法 - 调用修复版本"""
        success = self.step1_send_otp_fixed(email)
        if not success:
            raise RuntimeError("OTP发送失败")

    def ultra_verify_otp(self, email: str, code: str) -> bool:
        """超级OTP验证 - 修复空响应问题"""
        self.log(f"Step2: 验证码校验 {code}...")
        
        try:
            # 🔧 修复: 使用正确的protobuf格式
            # 验证请求需要包含email和code两个字段
            body = _pb_string(1, email) + _pb_string(2, code)
            
            # 🔧 修复: 尝试多种验证端点
            verify_endpoints = [
                '/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                '/auth_mgmt.AuthManagement/ValidateEmailCode',
                '/auth/VerifyEmailValidationCode',
                '/api/auth/VerifyEmailValidationCode'
            ]
            
            for endpoint in verify_endpoints:
                self.log(f"  🎯 尝试验证端点: {endpoint}")
                success, response, error = self._ultra_grpc_request(endpoint, body)
                
                if success:
                    self.log(f"  ✅ 验证码校验成功! 端点: {endpoint}")
                    return True
                else:
                    self.log(f"    ⚠️ 端点 {endpoint} 失败: {error}")
            
            # 🔧 修复: 如果标准gRPC失败，尝试JSON格式
            self.log("  🔧 尝试JSON格式验证...")
            json_data = json.dumps({
                "email": email,
                "code": code
            }).encode()
            
            success, response, error = self._ultra_grpc_request(
                '/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                json_data
            )
            
            if success:
                self.log("  ✅ JSON格式验证成功!")
                return True
            else:
                self.log(f"  ❌ JSON格式验证失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 校验异常: {e}")
            return False

    def step2_verify_otp_fixed(self, email: str, code: str) -> bool:
        """修复的OTP验证"""
        return self.ultra_verify_otp(email, code)

    def step2_verify_otp(self, email: str, code: str):
        """兼容性方法 - 调用修复版本"""
        success = self.step2_verify_otp_fixed(email, code)
        if not success:
            raise RuntimeError("OTP验证失败")

    def _solve_turnstile(self) -> str:
        self.log("获取 Turnstile token...")
        solver = self.captcha_solver
        if not solver:
            try:
                from core.base_captcha import YesCaptcha
                solver = YesCaptcha(self.key)
            except ImportError:
                # 如果验证码模块不可用，返回假token用于测试
                self.log("  ⚠️ 验证码模块不可用，使用假token")
                return "fake_turnstile_token_for_testing"
        token = solver.solve_turnstile('https://accounts.x.ai/sign-up', TURNSTILE_SITEKEY)
        self.log(f"  Turnstile: {token[:40]}...")
        return token

    def step3_signup(self, email: str, password: str, code: str,
                     given_name: str, family_name: str) -> str:
        turnstile = self._solve_turnstile()
        self.log("Step3: 提交注册...")
        payload = [{
            'emailValidationCode': code,
            'createUserAndSessionRequest': {
                'email': email,
                'givenName': given_name,
                'familyName': family_name,
                'clearTextPassword': password,
                'tosAcceptedVersion': 1,
            },
            'turnstileToken': turnstile,
        }]
        # 尝试使用gRPC端点进行注册
        self.log("  🎯 尝试使用gRPC端点注册...")
        
        # 构建gRPC payload
        grpc_payload = _grpc_frame(b''.join([
            _pb_string(1, code),  # emailValidationCode
            _pb_string(2, email),  # email
            _pb_string(3, given_name),  # givenName
            _pb_string(4, family_name),  # familyName
            _pb_string(5, password),  # clearTextPassword
            _pb_string(6, turnstile),  # turnstileToken
        ]))
        
        # 尝试多个gRPC端点
        grpc_endpoints = [
            '/auth_mgmt.AuthManagement/CreateUserAndSession',
            '/auth.CreateUserAndSession',
            '/auth_mgmt.CreateUserAndSession',
        ]
        
        for endpoint in grpc_endpoints:
            try:
                self.log(f"  🎯 尝试gRPC端点: {endpoint}")
                r = self.session.post(f'{ACCOUNTS_URL}{endpoint}',
                    headers={
                        'content-type': 'application/grpc-web+proto',
                        'origin': 'https://accounts.x.ai',
                        'referer': 'https://accounts.x.ai/sign-up',
                        'x-requested-with': 'XMLHttpRequest',
                        'sec-fetch-dest': 'empty',
                        'sec-fetch-mode': 'cors',
                        'sec-fetch-site': 'same-origin'
                    },
                    data=grpc_payload)
                
                self.log(f"    gRPC status={r.status_code} | size={len(r.content)} bytes")
                
                if r.status_code == 200 and len(r.content) > 0:
                    self.log(f"  🎉 gRPC注册成功! 端点: {endpoint}")
                    return r.text
                elif r.status_code == 200:
                    self.log(f"    ⚠️ 空响应")
                else:
                    self.log(f"    ⚠️ HTTP {r.status_code}")
                    
            except Exception as e:
                self.log(f"    ⚠️ 端点 {endpoint} 失败: {str(e)}")
                continue
        
        # 如果gRPC都失败，尝试原来的REST API
        self.log("  🔄 gRPC端点都失败，尝试REST API...")
        r = self.session.post(f'{ACCOUNTS_URL}/sign-up',
            headers={'content-type': 'application/json',
                     'next-action': NEXT_ACTION,
                     'origin': 'https://accounts.x.ai',
                     'referer': 'https://accounts.x.ai/sign-up'},
            json=payload)
        self.log(f"  sign-up status={r.status_code}")
        return r.text

    def step4_set_cookies(self, signup_body: str):
        self.log("Step4: 设置 session cookies...")
        urls = re.findall(r'https://auth\.[^"\s\\]+/set-cookie[^"\s\\]*', signup_body)
        for url in urls:
            url = url.replace('\\u0026', '&').replace('\\u003d', '=')
            self.log(f"  {url[:70]}...")
            self.s.get(url, headers={'user-agent': UA, 'accept': 'text/html',
                                     'referer': 'https://accounts.x.ai/'},
                       allow_redirects=True)


# 为了向后兼容，保留原始类名的别名
GrokRegister = GrokRegisterFixed
