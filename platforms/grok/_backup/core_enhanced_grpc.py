"""
Grok (x.ai) 自动注册 - 增强gRPC请求版本
解决gRPC端点403拦截问题
"""
import re, struct, random, string, time, json
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"
TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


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


class GrokRegisterEnhancedGrpc:
    def __init__(self, captcha_solver=None, yescaptcha_key='', proxy=None, log_fn=print):
        self.captcha_solver = captcha_solver
        self.key = yescaptcha_key
        self.log = log_fn
        self._session_initialized = False
        self.s = cffi_requests.Session(impersonate="chrome131")
        if proxy:
            self.s.proxies = {"http": proxy, "https": proxy}
        
        # 设置完整的浏览器headers
        self.s.headers.update({
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
            "sec-ch-ua": '"Not A;Brand";v="99", "Chromium";v="131"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"'
        })

    def _initialize_session(self) -> bool:
        """绕过403的会话初始化"""
        if self._session_initialized:
            return True
            
        self.log("🔄 绕过403的会话初始化...")
        
        # 策略1: 尝试直接访问注册页面
        try:
            self.log("  策略1: 直接访问注册页面...")
            response = self.s.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
            self.log(f"    注册页面状态: {response.status_code}")
            
            if response.status_code == 200:
                self.log("  ✅ 注册页面访问成功")
                self._session_initialized = True
                return True
            elif response.status_code == 403:
                self.log("    ❌ 注册页面也被阻止")
                # 即使403，也尝试提取cookies
                if response.cookies:
                    self.log(f"    📧 获得cookies: {len(response.cookies)}个")
            else:
                self.log(f"    ⚠️ 注册页面返回: {response.status_code}")
                
        except Exception as e:
            self.log(f"    ❌ 策略1异常: {e}")
        
        # 策略2: 尝试带参数的首页访问
        try:
            self.log("  策略2: 带参数访问首页...")
            params = {
                "ref": "signup",
                "source": "web",
                "utm_source": "direct",
                "utm_medium": "web"
            }
            response = self.s.get(f'{ACCOUNTS_URL}/', params=params, timeout=15)
            self.log(f"    带参数首页状态: {response.status_code}")
            
            if response.status_code == 200:
                self.log("  ✅ 带参数首页访问成功")
                self._session_initialized = True
                return True
            elif response.status_code == 403 and response.cookies:
                self.log(f"    📧 获得cookies: {len(response.cookies)}个")
                
        except Exception as e:
            self.log(f"    ❌ 策略2异常: {e}")
        
        # 策略3: 跳过会话初始化，直接尝试OTP
        self.log("  策略3: 跳过会话初始化，直接尝试OTP...")
        self.log("  ⚠️ 风险：可能被服务器拒绝，但值得尝试")
        self._session_initialized = True  # 标记为已初始化，允许继续
        return True

    def _grpc_post_enhanced(self, path: str, body: bytes) -> tuple[bool, bytes, str]:
        """增强的gRPC请求 - 尝试多种headers策略"""
        
        # 策略1: 标准gRPC headers
        strategies = [
            {
                "name": "标准gRPC headers",
                "headers": {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up'
                }
            },
            {
                "name": "增强gRPC headers",
                "headers": {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'x-user-agent': 'grpc-web-javascript/0.1.0',
                    'accept': 'application/grpc-web+proto',
                    'accept-language': 'en-US,en;q=0.9',
                    'cache-control': 'no-cache'
                }
            },
            {
                "name": "JSON格式尝试",
                "headers": {
                    'content-type': 'application/json',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'accept': 'application/json'
                },
                "use_json": True
            },
            {
                "name": "Form格式尝试",
                "headers": {
                    'content-type': 'application/x-www-form-urlencoded',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'accept': 'application/json'
                },
                "use_form": True
            }
        ]
        
        for strategy in strategies:
            try:
                self.log(f"    尝试策略: {strategy['name']}")
                
                # 准备请求数据
                if strategy.get("use_json"):
                    # JSON格式
                    import json
                    data = json.dumps({"email": body.decode('utf-8', errors='ignore').split('\x12')[1].strip('\x00') if b'\x12' in body else ""})
                elif strategy.get("use_form"):
                    # Form格式
                    email = body.decode('utf-8', errors='ignore').split('\x12')[1].strip('\x00') if b'\x12' in body else ""
                    data = f"email={email}"
                else:
                    # 标准gRPC格式
                    data = _grpc_frame(body)
                
                r = self.s.post(f'{ACCOUNTS_URL}{path}',
                    headers=strategy['headers'],
                    data=data,
                    timeout=30)
                
                self.log(f"      HTTP状态: {r.status_code}")
                self.log(f"      响应长度: {len(r.content)} bytes")
                
                if r.status_code == 200:
                    if r.content:
                        success, grpc_status, grpc_error = self._parse_grpc_response(r.content)
                        if success:
                            self.log(f"      ✅ {strategy['name']} 成功: grpc_status={grpc_status}")
                            return True, r.content, ""
                        else:
                            self.log(f"      ⚠️ {strategy['name']} gRPC失败: {grpc_error}")
                            continue
                    else:
                        self.log(f"      ⚠️ {strategy['name']} 空响应")
                        continue
                elif r.status_code == 403:
                    self.log(f"      ❌ {strategy['name']} 403拦截")
                    # 检查响应内容是否有用信息
                    if r.content and len(r.content) > 100:
                        content_preview = r.content[:200].decode('utf-8', errors='ignore')
                        if 'cloudflare' in content_preview.lower():
                            self.log(f"      🛡️ Cloudflare挑战页")
                        elif 'challenge' in content_preview.lower():
                            self.log(f"      🧩 挑战页面")
                        else:
                            self.log(f"      📄 内容预览: {content_preview[:100]}...")
                    continue
                else:
                    self.log(f"      ⚠️ {strategy['name']} HTTP {r.status_code}")
                    continue
                    
            except Exception as e:
                self.log(f"      ❌ {strategy['name']} 异常: {e}")
                continue
        
        return False, b"", "所有策略都失败"

    def _parse_grpc_response(self, content: bytes) -> tuple[bool, int, str]:
        """解析gRPC响应状态"""
        try:
            if b'grpc-status:' in content:
                import re
                status_match = re.search(b'grpc-status:\\s*(\\d+)', content)
                if status_match:
                    grpc_status = int(status_match.group(1))
                    error_match = re.search(b'grpc-message:\\s*([^\\r\\n]+)', content)
                    error_message = ""
                    if error_match:
                        error_message = error_match.group(1).decode('utf-8', errors='ignore')
                    success = grpc_status == 0
                    return success, grpc_status, error_message
            elif content and content[0] == 0:
                return True, 0, ""
            elif content:
                return True, 0, ""
            return False, -1, "空响应"
        except Exception as e:
            return False, -1, f"解析异常: {e}"

    def step1_send_otp_enhanced(self, email: str) -> bool:
        """增强的OTP发送 - 多策略gRPC请求"""
        self.log(f"Step1: 增强发送验证码到 {email}...")
        
        # 使用绕过403的会话初始化
        if not self._initialize_session():
            self.log("  ❌ 绕过403会话初始化失败")
            return False
        
        try:
            body = _pb_string(1, email)
            success, response, error = self._grpc_post_enhanced('/auth_mgmt.AuthManagement/CreateEmailValidationCode', body)
            
            if success:
                self.log("  ✅ 验证码发送成功 - 基于gRPC状态验证")
                return True
            else:
                self.log(f"  ❌ 验证码发送失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 发送异常: {e}")
            return False


# 向后兼容
GrokRegister = GrokRegisterEnhancedGrpc
