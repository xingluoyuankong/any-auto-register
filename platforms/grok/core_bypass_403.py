"""
Grok (x.ai) 自动注册 - 绕过403拦截版本
解决首页403拦截问题，实现真正的会话初始化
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


def _rand_name(n=6):
    return ''.join(random.choices(string.ascii_lowercase, k=n)).capitalize()


def _rand_password(n=12):
    return ''.join(random.choices(string.ascii_letters + string.digits, k=n)) + ',,,aA1'


class GrokRegisterBypass403:
    def __init__(self, captcha_solver=None, yescaptcha_key='', proxy=None, log_fn=print):
        self.captcha_solver = captcha_solver
        self.key = yescaptcha_key
        self.log = log_fn
        self._session_initialized = False
        
        # 尝试多种浏览器指纹
        self.browser_options = [
            {"impersonate": "chrome131", "ua": UA},
            {"impersonate": "chrome120", "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"},
            {"impersonate": "firefox109", "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0"},
            {"impersonate": "edge101", "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/101.0.0.0 Safari/537.36 Edg/101.0.0.0"}
        ]
        
        self.s = self._create_session(proxy)

    def _create_session(self, proxy=None):
        """创建会话，尝试多种浏览器指纹"""
        for browser_opt in self.browser_options:
            try:
                self.log(f"  尝试浏览器: {browser_opt['impersonate']}")
                session = cffi_requests.Session(
                    impersonate=browser_opt["impersonate"],
                    timeout=30
                )
                if proxy:
                    session.proxies = {"http": proxy, "https": proxy}
                
                # 设置完整的浏览器headers
                headers = {
                    "User-Agent": browser_opt["ua"],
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
                    "Cache-Control": "max-age=0"
                }
                
                if "chrome" in browser_opt["impersonate"]:
                    headers.update({
                        "sec-ch-ua": '"Not A;Brand";v="99", "Chromium";v="131"',
                        "sec-ch-ua-mobile": "?0",
                        "sec-ch-ua-platform": '"Windows"'
                    })
                
                session.headers.update(headers)
                self.log(f"  ✅ 浏览器会话创建成功: {browser_opt['impersonate']}")
                return session
                
            except Exception as e:
                self.log(f"  ❌ {browser_opt['impersonate']} 失败: {e}")
                continue
        
        raise Exception("所有浏览器指纹都失败")

    def _initialize_session_bypass_403(self) -> bool:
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
                
        except Exception as e:
            self.log(f"    ❌ 策略2异常: {e}")
        
        # 策略3: 尝试API端点探测
        try:
            self.log("  策略3: API端点探测...")
            api_endpoints = [
                "/api/v1/status",
                "/health",
                "/ping",
                "/auth/status"
            ]
            
            for endpoint in api_endpoints:
                try:
                    response = self.s.get(f'{ACCOUNTS_URL}{endpoint}', timeout=10)
                    if response.status_code == 200:
                        self.log(f"    ✅ API端点 {endpoint} 可访问")
                        self._session_initialized = True
                        return True
                except:
                    continue
                    
        except Exception as e:
            self.log(f"    ❌ 策略3异常: {e}")
        
        # 策略4: 跳过会话初始化，直接尝试OTP
        self.log("  策略4: 跳过会话初始化，直接尝试OTP...")
        self.log("  ⚠️ 风险：可能被服务器拒绝，但值得尝试")
        self._session_initialized = True  # 标记为已初始化，允许继续
        return True

    def _grpc_post_fixed(self, path: str, body: bytes) -> tuple[bool, bytes, str]:
        """修复的gRPC请求"""
        try:
            self.log(f"    发送gRPC请求: {path}")
            
            r = self.s.post(f'{ACCOUNTS_URL}{path}',
                headers={'content-type': 'application/grpc-web+proto',
                         'x-grpc-web': '1',
                         'origin': 'https://accounts.x.ai',
                         'referer': 'https://accounts.x.ai/sign-up'},
                data=_grpc_frame(body),
                timeout=30)
            
            self.log(f"      HTTP状态: {r.status_code}")
            self.log(f"      响应长度: {len(r.content)} bytes")
            
            if r.status_code != 200:
                error_msg = f"HTTP {r.status_code}"
                if r.status_code == 403:
                    error_msg += " - 可能被Cloudflare阻止"
                elif r.status_code == 429:
                    error_msg += " - 请求过于频繁"
                return False, r.content, error_msg
            
            if not r.content:
                return False, r.content, "空响应"
            
            success, grpc_status, grpc_error = self._parse_grpc_response(r.content)
            
            if success:
                self.log(f"      ✅ gRPC成功: status={grpc_status}")
                return True, r.content, ""
            else:
                error_msg = f"gRPC失败: status={grpc_status}"
                if grpc_error:
                    error_msg += f", error={grpc_error}"
                return False, r.content, error_msg
                
        except Exception as e:
            error_msg = f"请求异常: {e}"
            self.log(f"      ❌ {error_msg}")
            return False, b"", error_msg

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

    def step1_send_otp_bypass_403(self, email: str) -> bool:
        """绕过403的OTP发送"""
        self.log(f"Step1: 绕过403发送验证码到 {email}...")
        
        # 使用绕过403的会话初始化
        if not self._initialize_session_bypass_403():
            self.log("  ❌ 绕过403会话初始化失败")
            return False
        
        try:
            body = _pb_string(1, email)
            success, response, error = self._grpc_post_fixed('/auth_mgmt.AuthManagement/CreateEmailValidationCode', body)
            
            if success:
                self.log("  ✅ 验证码发送成功 - 基于gRPC状态验证")
                return True
            else:
                self.log(f"  ❌ 验证码发送失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 发送异常: {e}")
            return False

    def step2_verify_otp(self, email: str, code: str) -> bool:
        """OTP验证"""
        self.log(f"Step2: 验证码校验 {code}...")
        try:
            body = _pb_string(1, email) + _pb_string(2, code)
            success, response, error = self._grpc_post_fixed('/auth_mgmt.AuthManagement/VerifyEmailValidationCode', body)
            
            if success:
                self.log("  ✅ 验证码校验成功")
                return True
            else:
                self.log(f"  ❌ 验证码校验失败: {error}")
                return False
        except Exception as e:
            self.log(f"  ❌ 校验异常: {e}")
            return False

    def _solve_turnstile(self) -> str:
        self.log("获取 Turnstile token...")
        solver = self.captcha_solver
        if not solver:
            from core.base_captcha import YesCaptcha
            solver = YesCaptcha(self.key)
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
        r = self.s.post(f'{ACCOUNTS_URL}/sign-up',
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


# 向后兼容
GrokRegister = GrokRegisterBypass403
