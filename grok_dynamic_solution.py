#!/usr/bin/env python3
"""
动态指纹轮换解决方案
解决Cloudflare阻止问题：多重指纹 + 动态轮换 + 智能重试
"""
import os
import sys
import time
import json
import random
import struct
import secrets
import string
import hashlib
import re
from typing import Optional, Dict, Any, List, Tuple
from pathlib import Path

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入必要的库
try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

# 导入邮箱服务
try:
    from optimized_email_service import OptimizedEmailService
    EMAIL_SERVICE_AVAILABLE = True
except ImportError:
    EMAIL_SERVICE_AVAILABLE = False

# 导入验证码服务
try:
    from core.base_captcha import YesCaptcha
    CAPTCHA_AVAILABLE = True
except ImportError:
    CAPTCHA_AVAILABLE = False


class DynamicGrokSolution:
    """动态指纹轮换Grok注册解决方案"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    # 扩展的浏览器指纹库
    DYNAMIC_FINGERPRINTS = [
        {
            "name": "chrome_133",
            "impersonate": BrowserType.chrome133a,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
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
            "name": "chrome_131",
            "impersonate": BrowserType.chrome131,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                "Accept-Encoding": "gzip, deflate, br, zstd",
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
            "name": "chrome_136",
            "impersonate": BrowserType.chrome136,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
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
            "name": "chrome_120",
            "impersonate": BrowserType.chrome120,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "Connection": "keep-alive"
            }
        }
    ]
    
    def __init__(self, proxy: Optional[str] = None, log_fn=print):
        self.log = log_fn
        self.proxy = proxy
        self.session = None
        self.current_fingerprint = None
        self.session_cookies = {}
        self.request_count = 0
        self.email_service = None
        self.captcha_service = None
        self.fingerprint_index = 0
        self.max_retries = 3
        
        # 初始化服务
        self._init_services()
    
    def _init_services(self):
        """初始化服务"""
        # 初始化邮箱服务
        if EMAIL_SERVICE_AVAILABLE:
            try:
                self.email_service = OptimizedEmailService()
                self.log("✅ 优化邮箱服务初始化成功")
            except Exception as e:
                self.log(f"⚠️ 邮箱服务初始化失败: {e}")
        
        # 初始化验证码服务
        if CAPTCHA_AVAILABLE:
            try:
                self.captcha_service = YesCaptcha("")
                self.log("✅ 验证码服务初始化成功")
            except Exception as e:
                self.log(f"⚠️ 验证码服务初始化失败: {e}")
    
    def _create_session_with_fingerprint(self, fingerprint_index: int = None):
        """使用指定指纹创建会话"""
        if not CURL_CFFI_AVAILABLE:
            raise Exception("curl_cffi 不可用")
        
        # 选择指纹
        if fingerprint_index is not None:
            self.fingerprint_index = fingerprint_index
        else:
            self.fingerprint_index = (self.fingerprint_index + 1) % len(self.DYNAMIC_FINGERPRINTS)
        
        self.current_fingerprint = self.DYNAMIC_FINGERPRINTS[self.fingerprint_index]
        
        self.log(f"🔄 使用指纹 #{self.fingerprint_index}: {self.current_fingerprint['name']}")
        
        # 创建新会话
        self.session = cffi_requests.Session(
            impersonate=self.current_fingerprint["impersonate"],
            timeout=30,
            verify=False
        )
        
        # 设置代理
        if self.proxy:
            self.session.proxies = {"http": self.proxy, "https": self.proxy}
        
        # 设置headers
        self.session.headers.update(self.current_fingerprint["headers"])
    
    def _add_smart_delay(self, min_delay: float = 1.0, max_delay: float = 3.0):
        """智能延迟"""
        delay = random.uniform(min_delay, max_delay)
        time.sleep(delay)
        self.request_count += 1
    
    def _initialize_session_with_retry(self) -> bool:
        """带重试的会话初始化"""
        self.log("🔄 初始化会话（带重试）...")
        
        for attempt in range(self.max_retries):
            try:
                self.log(f"  尝试 #{attempt + 1}/{self.max_retries}")
                
                # 创建新会话
                self._create_session_with_fingerprint()
                
                # 访问首页
                self._add_smart_delay(1.0, 2.0)
                response = self.session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
                self.log(f"    首页状态: {response.status_code}")
                
                if response.status_code == 403:
                    self.log(f"    ❌ 首页被阻止，尝试下一个指纹")
                    continue
                
                # 保存cookies
                if response.cookies:
                    self.session_cookies.update(dict(response.cookies))
                
                # 访问注册页面
                self._add_smart_delay(2.0, 4.0)
                response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
                self.log(f"    注册页面状态: {response.status_code}")
                
                if response.cookies:
                    self.session_cookies.update(dict(response.cookies))
                
                # 检查是否成功
                if response.status_code == 200:
                    if "cloudflare" not in response.text.lower():
                        self.log(f"    ✅ 会话初始化成功（指纹 #{self.fingerprint_index}）")
                        return True
                    elif "accounts.x.ai" in response.text or "sign-up" in response.text:
                        self.log(f"    ✅ 会话初始化成功（指纹 #{self.fingerprint_index}）")
                        return True
                    else:
                        self.log(f"    ❌ 仍在Cloudflare页面，尝试下一个指纹")
                        continue
                else:
                    self.log(f"    ❌ 注册页面失败: {response.status_code}")
                    continue
                    
            except Exception as e:
                self.log(f"    ❌ 尝试 #{attempt + 1} 异常: {e}")
                continue
        
        self.log("❌ 所有指纹尝试失败")
        return False
    
    def _create_temp_email(self) -> Optional[Tuple[str, str]]:
        """创建临时邮箱"""
        if not self.email_service:
            self.log("❌ 邮箱服务不可用")
            return None
        
        try:
            email, token = self.email_service.get_email_and_token()
            if email and token:
                self.log(f"✅ 临时邮箱创建成功: {email}")
                return email, token
            else:
                self.log("❌ 邮箱创建失败")
                return None
        except Exception as e:
            self.log(f"❌ 邮箱创建异常: {e}")
            return None
    
    def _wait_for_verification_code(self, email: str, email_token: str, timeout: int = 120) -> Optional[str]:
        """等待验证码"""
        self.log(f"⏳ 等待验证码 (最大 {timeout}s)...")
        
        if not self.email_service:
            self.log("❌ 邮箱服务不可用")
            return None
        
        try:
            code = self.email_service.wait_for_verification_code(email, email_token, timeout)
            if code:
                self.log(f"✅ 验证码获取成功: {code}")
                return code
            else:
                self.log("❌ 验证码获取超时")
                return None
        except Exception as e:
            self.log(f"❌ 验证码获取异常: {e}")
            return None
    
    def _solve_turnstile(self) -> str:
        """解决Turnstile验证码"""
        self.log("🔄 解决Turnstile验证码...")
        
        if not self.captcha_service:
            self.log("❌ 验证码服务不可用")
            return ""
        
        try:
            token = self.captcha_service.solve_turnstile(
                'https://accounts.x.ai/sign-up', 
                self.TURNSTILE_SITEKEY
            )
            if token:
                self.log(f"✅ Turnstile token获取成功: {token[:40]}...")
                return token
        except Exception as e:
            self.log(f"⚠️ Turnstile解决失败: {e}")
        
        return ""
    
    def _pb_string(self, field: int, value: str) -> bytes:
        """protobuf字符串编码"""
        encoded = value.encode('utf-8')
        tag = (field << 3) | 2
        return self._varint(tag) + self._varint(len(encoded)) + encoded
    
    def _varint(self, n: int) -> bytes:
        """变长整数编码"""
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
    
    def _grpc_frame(self, body: bytes) -> bytes:
        """gRPC帧格式"""
        return b'\x00' + struct.pack('>I', len(body)) + body
    
    def _grpc_post(self, path: str, body: bytes) -> bytes:
        """gRPC POST请求"""
        self._add_smart_delay(1.0, 2.0)
        
        headers = {
            'content-type': 'application/grpc-web+proto',
            'x-grpc-web': '1',
            'x-user-agent': 'grpc-web-javascript/0.1.0',
            'grpc-timeout': '20000S',
            'Origin': 'https://accounts.x.ai',
            'Referer': 'https://accounts.x.ai/sign-up',
            'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
            'X-Client-Protocol': 'grpc-web',
        }
        
        response = self.session.post(
            f'{self.ACCOUNTS_URL}{path}',
            headers=headers,
            data=self._grpc_frame(body),
            timeout=20
        )
        
        if response.cookies:
            self.session_cookies.update(dict(response.cookies))
        
        return response.content
    
    def step1_send_otp(self, email: str) -> bool:
        """发送OTP"""
        self.log(f"📧 Step1: 发送OTP到 {email}...")
        
        if not hasattr(self, '_session_initialized'):
            if not self._initialize_session_with_retry():
                return False
            self._session_initialized = True
        
        try:
            body = self._pb_string(1, email)
            response = self._grpc_post('/auth_mgmt.AuthManagement/CreateEmailValidationCode', body)
            
            if b'grpc-status:0' in response:
                self.log("  ✅ 验证码已发送")
                return True
            else:
                self.log(f"  ❌ 发送失败: {response}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 发送异常: {e}")
            return False
    
    def step2_verify_otp(self, email: str, code: str) -> bool:
        """验证OTP"""
        self.log(f"🔍 Step2: 验证OTP {code}...")
        
        try:
            body = self._pb_string(1, email) + self._pb_string(2, code)
            response = self._grpc_post('/auth_mgmt.AuthManagement/VerifyEmailValidationCode', body)
            
            ok = b'grpc-status:0' in response
            self.log(f"  校验结果: {'✅ OK' if ok else '❌ FAIL'}")
            return ok
            
        except Exception as e:
            self.log(f"  ❌ 校验异常: {e}")
            return False
    
    def step3_signup(self, email: str, password: str, code: str,
                     given_name: str, family_name: str) -> str:
        """提交注册"""
        self.log("🔄 Step3: 提交注册...")
        
        try:
            # 获取Turnstile token
            turnstile = self._solve_turnstile()
            if not turnstile:
                self.log("  ❌ 无法获取Turnstile token")
                return ""
            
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
                'next-action': self.NEXT_ACTION,
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                'X-Requested-With': 'XMLHttpRequest',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            }
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=25
            )
            
            self.log(f"  注册响应状态: {response.status_code}")
            self.log(f"  响应内容: {response.text[:200]}...")
            
            if response.cookies:
                self.session_cookies.update(dict(response.cookies))
            
            return response.text
            
        except Exception as e:
            self.log(f"  ❌ 注册异常: {e}")
            return ""
    
    def step4_set_cookies(self, signup_body: str) -> bool:
        """设置cookies"""
        self.log("🍪 Step4: 设置cookies...")
        
        try:
            urls = re.findall(r'https://auth\.[^"\s\\]+/set-cookie[^"\s\\]*', signup_body)
            
            for url in urls:
                url = url.replace('\\u0026', '&').replace('\\u003d', '=')
                self.log(f"  处理cookie URL: {url[:70]}...")
                
                self._add_smart_delay(0.5, 1.5)
                
                headers = {
                    'User-Agent': self.current_fingerprint["headers"]["User-Agent"],
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Accept-Language': self.current_fingerprint["headers"]["Accept-Language"],
                    'Referer': 'https://accounts.x.ai/',
                }
                
                response = self.session.get(url, headers=headers, allow_redirects=True, timeout=15)
                self.log(f"    Cookie设置状态: {response.status_code}")
                
                if response.cookies:
                    self.session_cookies.update(dict(response.cookies))
            
            self.log("  ✅ Cookies设置完成")
            return True
            
        except Exception as e:
            self.log(f"  ❌ Cookie设置异常: {e}")
            return False
    
    def register_grok_dynamic(self) -> Dict[str, Any]:
        """动态Grok注册流程"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "cookies": {},
            "error": None,
            "steps": {},
            "fingerprint_used": None
        }
        
        try:
            # 步骤1: 创建邮箱
            email_result = self._create_temp_email()
            if not email_result:
                result["error"] = "邮箱创建失败"
                return result
            
            email, email_token = email_result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤2: 发送OTP（带重试）
            if not self.step1_send_otp(email):
                result["error"] = "OTP发送失败"
                return result
            
            result["steps"]["otp_sent"] = True
            result["fingerprint_used"] = self.current_fingerprint["name"]
            
            # 步骤3: 等待验证码
            code = self._wait_for_verification_code(email, email_token, timeout=120)
            if not code:
                result["error"] = "验证码获取超时"
                return result
            
            result["steps"]["code_received"] = True
            
            # 步骤4: 验证OTP
            if not self.step2_verify_otp(email, code):
                result["error"] = "OTP验证失败"
                return result
            
            result["steps"]["otp_verified"] = True
            
            # 步骤5: 生成密码
            password = f"Test{secrets.token_hex(4)}!A1#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            # 步骤6: 提交注册
            signup_response = self.step3_signup(
                email, password, code, "Test", "User"
            )
            
            if not signup_response:
                result["error"] = "注册提交失败"
                return result
            
            result["steps"]["signup_submitted"] = True
            
            # 步骤7: 设置cookies
            if not self.step4_set_cookies(signup_response):
                result["error"] = "Cookie设置失败"
                return result
            
            result["steps"]["cookies_set"] = True
            
            # 提取token
            token = self._extract_token(signup_response)
            if token:
                result["token"] = token
            
            result["cookies"] = self.session_cookies
            result["success"] = True
            
            self.log("✅ Grok注册完成!")
            return result
            
        except Exception as e:
            result["error"] = str(e)
            self.log(f"❌ 注册异常: {e}")
            return result
    
    def _extract_token(self, response_text: str) -> Optional[str]:
        """提取token"""
        try:
            patterns = [
                r'"token":"([^"]+)"',
                r'"authToken":"([^"]+)"',
                r'"accessToken":"([^"]+)"',
                r'token=([^&\s]+)',
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, response_text)
                if matches:
                    return matches[0]
        except:
            pass
        
        return None


def test_dynamic_solution():
    """测试动态解决方案"""
    print("🎯 测试动态指纹轮换Grok注册解决方案")
    print("=" * 60)
    
    try:
        solution = DynamicGrokSolution(log_fn=print)
        
        # 执行完整注册
        result = solution.register_grok_dynamic()
        
        print(f"\n📊 注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  Token: {result['token']}")
        print(f"  Cookies数量: {len(result['cookies'])}")
        print(f"  使用指纹: {result['fingerprint_used']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        if result['success']:
            save_result(result)
        
        return result['success']
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False


def save_result(result: Dict[str, Any]):
    """保存注册结果"""
    try:
        results_dir = Path("registration_results")
        results_dir.mkdir(exist_ok=True)
        
        result_file = results_dir / f"grok_dynamic_{int(time.time())}.json"
        
        result_data = {
            "timestamp": time.time(),
            "success": result["success"],
            "email": result["email"],
            "password": result["password"],
            "token": result["token"],
            "cookies": result["cookies"],
            "fingerprint_used": result["fingerprint_used"],
            "steps": result["steps"],
            "error": result["error"]
        }
        
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result_data, f, indent=2, ensure_ascii=False)
        
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"⚠️ 结果保存失败: {e}")


if __name__ == "__main__":
    test_dynamic_solution()
