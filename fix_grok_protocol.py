#!/usr/bin/env python3
"""
修复Grok协议实现
对比grok-register-main找出缺失的关键部分
"""
import os
import sys
import time
import json
import re
import struct
import random
import string
from typing import Optional

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from curl_cffi import requests as cffi_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    import requests

class FixedGrokRegister:
    """修复后的Grok注册类"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    # 更完整的UA和headers（来自grok-register-main）
    def _get_random_ua(self):
        profiles = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
        ]
        return random.choice(profiles)
    
    def __init__(self, captcha_solver=None, yescaptcha_key='', proxy=None, log_fn=print):
        self.captcha_solver = captcha_solver
        self.key = yescaptcha_key
        self.log = log_fn
        
        # 创建session（参考grok-register-main的配置）
        if CURL_CFFI_AVAILABLE:
            self.s = cffi_requests.Session(impersonate="chrome131")
        else:
            self.s = requests.Session()
            # 设置重试策略
            from urllib3.util.retry import Retry
            from requests.adapters import HTTPAdapter
            retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
            adapter = HTTPAdapter(max_retries=retry)
            self.s.mount("https://", adapter)
            self.s.mount("http://", adapter)
        
        if proxy:
            self.s.proxies = {"http": proxy, "https": proxy}
        
        # 设置更完整的headers（关键修复）
        self._setup_headers()
    
    def _setup_headers(self):
        """设置完整的请求头"""
        ua = self._get_random_ua()
        
        # 基础headers
        self.s.headers.update({
            "User-Agent": ua,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
            "Accept-Encoding": "gzip, deflate, br",
            "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="131", "Chromium";v="131"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "Origin": "https://accounts.x.ai",
            "Referer": "https://accounts.x.ai/sign-up",
        })
        
        # 禁用SSL验证
        self.s.verify = False
    
    def _initialize_session(self):
        """初始化会话（关键步骤）"""
        self.log("🔄 初始化会话...")
        
        try:
            # 访问注册页面获取初始cookies和session
            response = self.s.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
            self.log(f"  初始化页面状态: {response.status_code}")
            
            # 检查是否有Set-Cookie
            if response.cookies:
                self.log(f"  获得cookies: {len(response.cookies)} 个")
            
            return True
        except Exception as e:
            self.log(f"  ❌ 初始化失败: {e}")
            return False
    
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
        # 设置gRPC专用headers
        headers = {
            'content-type': 'application/grpc-web+proto',
            'x-grpc-web': '1',
            'x-user-agent': 'grpc-web-javascript/0.1.0',
            'Origin': 'https://accounts.x.ai',
            'Referer': 'https://accounts.x.ai/sign-up',
        }
        
        response = self.s.post(
            f'{self.ACCOUNTS_URL}{path}',
            headers=headers,
            data=self._grpc_frame(body),
            timeout=15
        )
        
        self.log(f"  gRPC响应状态: {response.status_code}")
        return response.content
    
    def _solve_turnstile(self) -> str:
        """解决Turnstile验证码"""
        self.log("🔄 获取Turnstile token...")
        
        solver = self.captcha_solver
        if not solver:
            try:
                from core.base_captcha import YesCaptcha
                solver = YesCaptcha(self.key)
            except ImportError:
                self.log("  ❌ Turnstile求解器不可用")
                return ""
        
        try:
            token = solver.solve_turnstile('https://accounts.x.ai/sign-up', self.TURNSTILE_SITEKEY)
            self.log(f"  ✅ Turnstile token: {token[:40]}...")
            return token
        except Exception as e:
            self.log(f"  ❌ Turnstile解决失败: {e}")
            return ""
    
    def step1_send_otp(self, email: str):
        """步骤1: 发送OTP"""
        self.log(f"📧 Step1: 发送验证码到 {email}...")
        
        # 确保会话已初始化
        if not hasattr(self, '_session_initialized'):
            if not self._initialize_session():
                return False
            self._session_initialized = True
        
        try:
            body = self._pb_string(1, email)
            response = self._grpc_post('/auth_mgmt.AuthManagement/CreateEmailValidationCode', body)
            
            # 检查响应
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
        """步骤2: 验证OTP"""
        self.log(f"🔍 Step2: 验证码校验 {code}...")
        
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
        """步骤3: 提交注册"""
        self.log("🔄 Step3: 提交注册...")
        
        try:
            # 解决Turnstile
            turnstile = self._solve_turnstile()
            if not turnstile:
                self.log("  ❌ 无法获取Turnstile token")
                return ""
            
            # 构建payload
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
            
            # 设置注册专用headers
            headers = {
                'content-type': 'application/json',
                'next-action': self.NEXT_ACTION,
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
            }
            
            response = self.s.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=15
            )
            
            self.log(f"  注册响应状态: {response.status_code}")
            self.log(f"  响应内容: {response.text[:200]}...")
            
            return response.text
            
        except Exception as e:
            self.log(f"  ❌ 注册异常: {e}")
            return ""
    
    def step4_set_cookies(self, signup_body: str):
        """步骤4: 设置cookies"""
        self.log("🍪 Step4: 设置session cookies...")
        
        try:
            # 提取set-cookie URL
            urls = re.findall(r'https://auth\.[^"\s\\]+/set-cookie[^"\s\\]*', signup_body)
            
            for url in urls:
                url = url.replace('\\u0026', '&').replace('\\u003d', '=')
                self.log(f"  处理cookie URL: {url[:70]}...")
                
                # 设置cookie专用headers
                headers = {
                    'User-Agent': self._get_random_ua(),
                    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
                    'Referer': 'https://accounts.x.ai/',
                }
                
                response = self.s.get(url, headers=headers, allow_redirects=True, timeout=15)
                self.log(f"    Cookie设置状态: {response.status_code}")
            
            self.log("  ✅ Cookies设置完成")
            return True
            
        except Exception as e:
            self.log(f"  ❌ Cookie设置异常: {e}")
            return False


def test_fixed_grok():
    """测试修复后的Grok注册"""
    print("🎯 测试修复后的Grok协议实现")
    print("=" * 60)
    
    # 创建注册实例
    grok = FixedGrokRegister(log_fn=print)
    
    # 测试邮箱
    test_email = "test@example.com"
    
    try:
        # 步骤1: 发送OTP
        print("\n📧 测试步骤1: 发送OTP")
        success = grok.step1_send_otp(test_email)
        
        if success:
            print("✅ 步骤1成功")
        else:
            print("❌ 步骤1失败")
            return False
        
        # 步骤2: 验证OTP（需要真实验证码）
        print("\n🔍 测试步骤2: 验证OTP")
        test_code = "123456"  # 测试代码
        verified = grok.step2_verify_otp(test_email, test_code)
        
        if verified:
            print("✅ 步骤2成功")
        else:
            print("❌ 步骤2失败（预期，因为使用测试验证码）")
        
        print("\n✅ 修复后的协议实现测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False


if __name__ == "__main__":
    test_fixed_grok()
