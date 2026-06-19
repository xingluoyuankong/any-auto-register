"""
Grok (x.ai) 自动注册 - 终极绕过版本
解决gRPC端点403拦截问题，实现多维度绕过策略
"""
import re, struct, random, string, time, json, hashlib
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"
TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"

# 多种User-Agent轮换
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
]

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

class GrokRegisterUltimateBypass:
    def __init__(self, captcha_solver=None, yescaptcha_key='', proxy=None, log_fn=print):
        self.captcha_solver = captcha_solver
        self.key = yescaptcha_key
        self.log = log_fn
        self._session_initialized = False
        self.proxy = proxy
        
        # 随机选择User-Agent
        self.ua = random.choice(USER_AGENTS)
        self.log(f"🎭 使用User-Agent: {self.ua}")
        
        # 创建多个会话实例用于不同策略
        self.sessions = self._create_sessions()

    def _create_sessions(self):
        """创建多个不同配置的会话"""
        sessions = {}
        
        # 会话1: 标准Chrome
        sessions['chrome'] = cffi_requests.Session(
            impersonate="chrome131",
            timeout=30
        )
        
        # 会话2: Firefox
        sessions['firefox'] = cffi_requests.Session(
            impersonate="firefox109",
            timeout=30
        )
        
        # 会话3: Edge
        sessions['edge'] = cffi_requests.Session(
            impersonate="edge101",
            timeout=30
        )
        
        # 会话4: Safari
        sessions['safari'] = cffi_requests.Session(
            impersonate="safari15_3",
            timeout=30
        )
        
        # 配置代理
        if self.proxy:
            for session in sessions.values():
                session.proxies = {"http": self.proxy, "https": self.proxy}
        
        return sessions

    def _setup_session_headers(self, session, session_type='chrome'):
        """为会话设置完整的浏览器headers"""
        base_headers = {
            "User-Agent": self.ua,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Cache-Control": "max-age=0"
        }
        
        if session_type in ['chrome', 'edge']:
            base_headers.update({
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "sec-ch-ua": '"Not A;Brand";v="99", "Chromium";v="131"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"'
            })
        elif session_type == 'firefox':
            base_headers.update({
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1"
            })
        
        session.headers.update(base_headers)

    def _initialize_session_ultimate(self) -> bool:
        """终极会话初始化 - 多会话多策略"""
        if self._session_initialized:
            return True
            
        self.log("🔄 终极绕过会话初始化...")
        
        # 策略矩阵：会话类型 × 访问策略
        strategies = [
            ('chrome', 'direct_signup'),
            ('chrome', 'param_home'),
            ('firefox', 'direct_signup'),
            ('edge', 'direct_signup'),
            ('safari', 'direct_signup'),
        ]
        
        for session_type, access_type in strategies:
            try:
                session = self.sessions[session_type]
                self._setup_session_headers(session, session_type)
                
                self.log(f"  尝试: {session_type} + {access_type}")
                
                if access_type == 'direct_signup':
                    response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
                    self.log(f"    注册页面状态: {response.status_code}")
                    
                    if response.status_code == 200:
                        self.log(f"  ✅ {session_type} 注册页面访问成功")
                        self._active_session = session
                        self._session_initialized = True
                        return True
                    elif response.status_code == 403 and response.cookies:
                        self.log(f"    📧 获得cookies: {len(response.cookies)}个")
                        # 即使403，如果有cookies也继续尝试
                        self._active_session = session
                        self._session_initialized = True
                        return True
                        
                elif access_type == 'param_home':
                    params = {
                        "ref": "signup",
                        "source": "web",
                        "utm_source": "direct",
                        "utm_medium": "web",
                        "ts": str(int(time.time()))
                    }
                    response = session.get(f'{ACCOUNTS_URL}/', params=params, timeout=15)
                    self.log(f"    带参数首页状态: {response.status_code}")
                    
                    if response.status_code == 200:
                        self.log(f"  ✅ {session_type} 带参数首页访问成功")
                        self._active_session = session
                        self._session_initialized = True
                        return True
                    elif response.status_code == 403 and response.cookies:
                        self.log(f"    📧 获得cookies: {len(response.cookies)}个")
                        self._active_session = session
                        self._session_initialized = True
                        return True
                        
            except Exception as e:
                self.log(f"    ❌ {session_type} + {access_type} 异常: {e}")
                continue
        
        # 终极策略：即使全部失败，也选择一个会话继续
        self.log("  🚨 终极策略：强制使用chrome会话继续...")
        self._active_session = self.sessions['chrome']
        self._setup_session_headers(self._active_session, 'chrome')
        self._session_initialized = True
        return True

    def _grpc_post_ultimate(self, path: str, body: bytes) -> tuple[bool, bytes, str]:
        """终极gRPC请求 - 多维度绕过策略"""
        
        # 策略1: 标准gRPC (多会话)
        grpc_strategies = [
            {
                "name": "Chrome标准gRPC",
                "session": "chrome",
                "headers": {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up'
                },
                "format": "grpc"
            },
            {
                "name": "Firefox增强gRPC",
                "session": "firefox",
                "headers": {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'x-user-agent': 'grpc-web-javascript/0.1.0',
                    'accept': 'application/grpc-web+proto',
                    'accept-language': 'en-US,en;q=0.9'
                },
                "format": "grpc"
            },
            {
                "name": "Edge完整gRPC",
                "session": "edge",
                "headers": {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'x-user-agent': 'grpc-web-javascript/0.1.0',
                    'accept': 'application/grpc-web+proto',
                    'accept-language': 'en-US,en;q=0.9',
                    'cache-control': 'no-cache',
                    'pragma': 'no-cache'
                },
                "format": "grpc"
            },
            {
                "name": "JSON格式尝试",
                "session": "chrome",
                "headers": {
                    'content-type': 'application/json',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'accept': 'application/json',
                    'x-requested-with': 'XMLHttpRequest'
                },
                "format": "json"
            },
            {
                "name": "Form格式尝试",
                "session": "firefox",
                "headers": {
                    'content-type': 'application/x-www-form-urlencoded',
                    'origin': 'https://accounts.x.ai',
                    'referer': 'https://accounts.x.ai/sign-up',
                    'accept': 'application/json'
                },
                "format": "form"
            }
        ]
        
        for strategy in grpc_strategies:
            try:
                self.log(f"    🎯 尝试策略: {strategy['name']}")
                
                session = self.sessions[strategy['session']]
                
                # 准备请求数据
                if strategy['format'] == 'json':
                    # JSON格式
                    email = body.decode('utf-8', errors='ignore').split('\x12')[1].strip('\x00') if b'\x12' in body else ""
                    data = json.dumps({"email": email})
                elif strategy['format'] == 'form':
                    # Form格式
                    email = body.decode('utf-8', errors='ignore').split('\x12')[1].strip('\x00') if b'\x12' in body else ""
                    data = f"email={email}"
                else:
                    # 标准gRPC格式
                    data = _grpc_frame(body)
                
                # 添加随机延迟模拟人类行为
                time.sleep(random.uniform(0.1, 0.5))
                
                r = session.post(f'{ACCOUNTS_URL}{path}',
                    headers=strategy['headers'],
                    data=data,
                    timeout=30)
                
                self.log(f"      HTTP状态: {r.status_code}")
                self.log(f"      响应长度: {len(r.content)} bytes")
                
                if r.status_code == 200:
                    if r.content:
                        success, grpc_status, grpc_error = self._parse_grpc_response(r.content)
                        if success:
                            self.log(f"      🎉 {strategy['name']} 成功! grpc_status={grpc_status}")
                            return True, r.content, ""
                        else:
                            self.log(f"      ⚠️ {strategy['name']} gRPC失败: {grpc_error}")
                            continue
                    else:
                        self.log(f"      ⚠️ {strategy['name']} 空响应")
                        continue
                elif r.status_code == 403:
                    self.log(f"      ❌ {strategy['name']} 403拦截")
                    # 分析响应内容
                    if len(r.content) > 100:
                        content_preview = r.content[:300].decode('utf-8', errors='ignore')
                        if 'cloudflare' in content_preview.lower():
                            self.log(f"      🛡️ Cloudflare挑战页")
                        elif 'challenge' in content_preview.lower():
                            self.log(f"      🧩 挑战页面")
                        elif 'captcha' in content_preview.lower():
                            self.log(f"      🤖 Captcha页面")
                        else:
                            self.log(f"      📄 内容预览: {content_preview[:150]}...")
                    continue
                elif r.status_code == 429:
                    self.log(f"      ⏰ {strategy['name']} 请求过于频繁")
                    time.sleep(random.uniform(1, 3))
                    continue
                else:
                    self.log(f"      ⚠️ {strategy['name']} HTTP {r.status_code}")
                    continue
                    
            except Exception as e:
                self.log(f"      ❌ {strategy['name']} 异常: {e}")
                continue
        
        return False, b"", "所有终极策略都失败"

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

    def step1_send_otp_ultimate(self, email: str) -> bool:
        """终极OTP发送 - 多维度绕过"""
        self.log(f"Step1: 🚀 终极绕过发送验证码到 {email}...")
        
        # 使用终极会话初始化
        if not self._initialize_session_ultimate():
            self.log("  ❌ 终极会话初始化失败")
            return False
        
        try:
            body = _pb_string(1, email)
            success, response, error = self._grpc_post_ultimate('/auth_mgmt.AuthManagement/CreateEmailValidationCode', body)
            
            if success:
                self.log("  🎉 验证码发送成功 - 终极绕过策略生效!")
                return True
            else:
                self.log(f"  ❌ 验证码发送失败: {error}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 发送异常: {e}")
            return False

    # 兼容性方法
    def step1_send_otp(self, email: str):
        """兼容性方法"""
        success = self.step1_send_otp_ultimate(email)
        if not success:
            raise RuntimeError("OTP发送失败")

    def step2_verify_otp(self, email: str, code: str) -> bool:
        """OTP验证"""
        self.log(f"Step2: 验证码校验 {code}...")
        try:
            body = _pb_string(1, email) + _pb_string(2, code)
            success, response, error = self._grpc_post_ultimate('/auth_mgmt.AuthManagement/VerifyEmailValidationCode', body)
            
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
        r = self._active_session.post(f'{ACCOUNTS_URL}/sign-up',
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
            self._active_session.get(url, headers={'user-agent': self.ua, 'accept': 'text/html',
                                     'referer': 'https://accounts.x.ai/'},
                       allow_redirects=True)


# 向后兼容
GrokRegister = GrokRegisterUltimateBypass
GrokRegisterFixed = GrokRegisterUltimateBypass
