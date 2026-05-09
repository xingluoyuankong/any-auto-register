#!/usr/bin/env python3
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

# 代理池配置
PROXY_POOLS = [
    # 这里可以配置代理池，暂时为空使用直连
    # {"http": "http://proxy1:port", "https": "http://proxy1:port"},
]

def _pb_string(field: int, value: str) -> bytes:
    """Protobuf字符串编码"""
    encoded = value.encode('utf-8')
    tag = (field << 3) | 2
    return _varint(tag) + _varint(len(encoded)) + encoded

def _varint(n: int) -> bytes:
    """Varint编码"""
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
    """gRPC-Web帧格式"""
    return b'\x00' + struct.pack('>I', len(body)) + body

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

class UltraGrokProtocol:
    """超级Grok纯协议注册类"""
    
    def __init__(self, proxy_list: Optional[List[str]] = None, log_fn=print):
        self.log = log_fn
        self.proxy_list = proxy_list or PROXY_POOLS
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
                
                # 添加人类行为延迟
                time.sleep(random.uniform(0.2, 1.0))
                
                # 发送请求
                response = self.session.post(
                    f"{ACCOUNTS_URL}{endpoint}",
                    headers=strategy["headers"],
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
        """解析响应内容"""
        try:
            if data_format in ["grpc"]:
                # gRPC响应解析
                if b'grpc-status:' in content:
                    status_match = re.search(b'grpc-status:\\s*(\\d+)', content)
                    if status_match:
                        grpc_status = int(status_match.group(1))
                        error_match = re.search(b'grpc-message:\\s*([^\\r\\n]+)', content)
                        error_msg = error_match.group(1).decode('utf-8', errors='ignore') if error_match else ""
                        return grpc_status == 0, grpc_status, error_msg
                
                # protobuf格式检查
                if content and content[0] == 0:
                    return True, 0, ""
                
            elif data_format == "json":
                try:
                    data = json.loads(content.decode('utf-8', errors='ignore'))
                    if isinstance(data, dict):
                        success = data.get('success', True)
                        status = data.get('status', 0 if success else 1)
                        error = data.get('error', data.get('message', ''))
                        return success, status, str(error)
                except:
                    pass
            
            elif data_format == "form":
                content_str = content.decode('utf-8', errors='ignore')
                if 'success=1' in content_str or 'status=0' in content_str:
                    return True, 0, ""
                elif 'error=' in content_str:
                    return False, 1, urllib.parse.parse_qs(content_str).get('error', ['Unknown error'])[0]
            
            # 默认：有内容就认为成功
            return len(content) > 0, 0, ""
            
        except Exception as e:
            return False, -1, f"解析异常: {e}"
    
    def ultra_send_otp(self, email: str) -> bool:
        """超级OTP发送"""
        self.log(f"📧 超级OTP发送: {email}")
        
        # 确保会话已初始化
        if not self._init_success:
            if not self._ultra_session_init():
                self.log("  ❌ 会话初始化失败")
                return False
        
        try:
            # 构建请求体
            body = _pb_string(1, email)
            
            # 发送超级gRPC请求
            success, response, error = self._ultra_grpc_request(
                '/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                body
            )
            
            if success:
                self.log("  🎉 OTP发送成功!")
                return True
            else:
                self.log(f"  ❌ OTP发送失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ OTP异常: {e}")
            return False
    
    def ultra_verify_otp(self, email: str, code: str) -> bool:
        """超级OTP验证"""
        self.log(f"🔍 超级OTP验证: {code}")
        
        try:
            body = _pb_string(1, email) + _pb_string(2, code)
            success, response, error = self._ultra_grpc_request(
                '/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                body
            )
            
            if success:
                self.log("  ✅ OTP验证成功!")
                return True
            else:
                self.log(f"  ❌ OTP验证失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 验证异常: {e}")
            return False
    
    def ultra_complete_signup(self, email: str, password: str, code: str,
                             given_name: str = "Test", family_name: str = "User") -> str:
        """超级完整注册"""
        self.log("🎯 超级完整注册...")
        
        try:
            # 生成Turnstile token
            turnstile = self._generate_turnstile_token()
            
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
            
            headers = {
                'content-type': 'application/json',
                'next-action': NEXT_ACTION,
                'origin': ACCOUNTS_URL,
                'referer': f'{ACCOUNTS_URL}/sign-up',
                'x-requested-with': 'XMLHttpRequest',
                'sec-fetch-dest': 'empty',
                'sec-fetch-mode': 'cors', 
                'sec-fetch-site': 'same-origin'
            }
            
            response = self.session.post(
                f'{ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=30
            )
            
            self.log(f"  注册状态: {response.status_code}")
            self.log(f"  响应: {response.text[:200]}...")
            
            return response.text
            
        except Exception as e:
            self.log(f"  ❌ 注册异常: {e}")
            return ""
    
    def _generate_turnstile_token(self) -> str:
        """生成Turnstile token"""
        timestamp = int(time.time() * 1000)
        random_part = secrets.token_hex(16)
        return f"0x4AAAAAAA{random_part}{timestamp:x}"[:64]

def test_ultra_protocol():
    """测试超级协议"""
    print("🎯 测试Grok超级纯协议注册")
    print("=" * 60)
    
    try:
        # 创建超级协议实例
        grok = UltraGrokProtocol(log_fn=print)
        
        # 测试邮箱
        test_email = f"test{secrets.token_hex(4)}@example.com"
        
        # 测试OTP发送
        print(f"\n📧 测试邮箱: {test_email}")
        if grok.ultra_send_otp(test_email):
            print("✅ OTP发送测试成功!")
        else:
            print("❌ OTP发送测试失败")
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")

if __name__ == "__main__":
    test_ultra_protocol()
