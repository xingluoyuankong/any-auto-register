#!/usr/bin/env python3
"""
终极requests注册解决方案
不依赖浏览器，直接使用requests模拟真实浏览器行为
"""
import os
import sys
import time
import json
import re
import secrets
import struct
from typing import Optional, Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class UltimateRequestsRegister:
    """终极requests注册解决方案"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        self.current_email = None
        
    def register(self) -> Dict[str, Any]:
        """执行完整的注册流程"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 创建邮箱
            email = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤2: 创建会话
            if not self._create_session():
                result["error"] = "会话创建失败"
                return result
            result["steps"]["session_created"] = True
            
            # 步骤3: 访问注册页面
            if not self._access_signup():
                result["error"] = "访问注册页面失败"
                return result
            result["steps"]["signup_accessed"] = True
            
            # 步骤4: 发送OTP
            if not self._send_otp(email):
                result["error"] = "OTP发送失败"
                return result
            result["steps"]["otp_sent"] = True
            
            # 步骤5: 获取验证码
            code = self._get_verification_code(email)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤6: 验证OTP
            if not self._verify_otp(email, code):
                result["error"] = "OTP验证失败"
                return result
            result["steps"]["otp_verified"] = True
            
            # 步骤7: 提交注册
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._submit_registration(email, password, code):
                result["success"] = True
                result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _create_email(self) -> Optional[str]:
        """创建邮箱"""
        try:
            self.log("📧 创建邮箱...")
            
            # 使用Guerrilla Mail
            response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
            if response.status_code == 200:
                data = response.json()
                email = data.get('email_addr')
                if email:
                    self.current_email = email
                    self.log(f"  ✅ Guerrilla Mail邮箱: {email}")
                    return email
            
            self.log("  ❌ 邮箱创建失败")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 邮箱创建异常: {e}")
            return None
    
    def _create_session(self) -> bool:
        """创建会话"""
        try:
            self.log("🔗 创建会话...")
            
            # 创建requests会话
            self.session = requests.Session()
            
            # 设置重试策略
            retry_strategy = Retry(
                total=3,
                backoff_factor=1,
                status_forcelist=[429, 500, 502, 503, 504],
            )
            adapter = HTTPAdapter(max_retries=retry_strategy)
            self.session.mount("http://", adapter)
            self.session.mount("https://", adapter)
            
            # 设置浏览器headers
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Cache-Control': 'max-age=0',
                'sec-ch-ua': '"Chromium";v="136", "Not;A=Brand";v="99", "Google Chrome";v="136"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
            })
            
            self.log("  ✅ 会话创建成功")
            return True
            
        except Exception as e:
            self.log(f"  ❌ 会话创建异常: {e}")
            return False
    
    def _access_signup(self) -> bool:
        """访问注册页面"""
        try:
            self.log("🚀 访问注册页面...")
            
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            if response.status_code == 200:
                self.log("  ✅ 成功访问注册页面")
                return True
            else:
                self.log(f"  ❌ 访问失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 访问注册页面异常: {e}")
            return False
    
    def _send_otp(self, email: str) -> bool:
        """发送OTP"""
        try:
            self.log(f"📧 发送OTP: {email}")
            
            # 方法1: 尝试gRPC
            if self._send_otp_grpc(email):
                self.log("  ✅ gRPC发送成功")
                return True
            
            # 方法2: 尝试HTTP表单
            if self._send_otp_form(email):
                self.log("  ✅ 表单发送成功")
                return True
            
            self.log("  ❌ 所有发送方法都失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
            return False
    
    def _send_otp_grpc(self, email: str) -> bool:
        """使用gRPC发送OTP"""
        try:
            # 构建gRPC请求
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            
            # gRPC-web格式
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'grpc-timeout': '20000S',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
            }
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=30
            )
            
            if response.status_code == 200 and b'grpc-status:0' in response.content:
                return True
            
            return False
            
        except Exception as e:
            self.log(f"    gRPC发送异常: {e}")
            return False
    
    def _send_otp_form(self, email: str) -> bool:
        """使用表单发送OTP"""
        try:
            # 获取CSRF token
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            # 查找CSRF token
            csrf_match = re.search(r'name=["\']csrf["\'] content=["\']([^"\']+)["\']', response.text)
            csrf_token = csrf_match.group(1) if csrf_match else ""
            
            # 构建表单数据
            form_data = {
                'email': email,
                'csrf': csrf_token,
                'action': 'send_otp',
            }
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Referer': f'{self.ACCOUNTS_URL}/sign-up',
                'X-Requested-With': 'XMLHttpRequest',
            }
            
            response = self.session.post(
                f"{self.ACCOUNTS_URL}/sign-up",
                headers=headers,
                data=form_data,
                timeout=30
            )
            
            return response.status_code == 200
            
        except Exception as e:
            self.log(f"    表单发送异常: {e}")
            return False
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 获取验证码: {email}")
            
            # 等待邮件到达
            start_time = time.time()
            
            while time.time() - start_time < 60:
                self.log(f"  检查邮件... ({int(time.time() - start_time)}s)")
                
                response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    emails = data.get('list', [])
                    
                    for email in emails:
                        body = email.get('body', '')
                        code = self._extract_code(body)
                        if code:
                            self.log(f"  ✅ 获取到验证码: {code}")
                            return code
                
                time.sleep(5)
            
            self.log("  ❌ 等待验证码超时")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 获取验证码异常: {e}")
            return None
    
    def _extract_code(self, content: str) -> Optional[str]:
        """提取验证码"""
        if not content:
            return None
        
        patterns = [
            r'(\d{6})',
            r'code[:\s]+(\d{4,6})',
            r'verification[:\s]+(\d{4,6})',
            r'(\d{4}[-\s]?\d{4})',
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                code = re.sub(r'[^\d]', '', matches[0])
                if len(code) >= 4:
                    return code
        
        return None
    
    def _verify_otp(self, email: str, code: str) -> bool:
        """验证OTP"""
        try:
            self.log(f"🔍 验证OTP: {code}")
            
            # 使用gRPC验证
            email_bytes = email.encode('utf-8')
            code_bytes = code.encode('utf-8')
            
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            body += b'\n' + bytes([len(code_bytes)]) + code_bytes
            
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'grpc-timeout': '20000S',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
            }
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=30
            )
            
            if response.status_code == 200 and b'grpc-status:0' in response.content:
                self.log("  ✅ OTP验证成功")
                return True
            
            self.log("  ❌ OTP验证失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ OTP验证异常: {e}")
            return False
    
    def _submit_registration(self, email: str, password: str, code: str) -> bool:
        """提交注册"""
        try:
            self.log("🎯 提交注册...")
            
            # 构建注册数据
            payload = [{
                'emailValidationCode': code,
                'createUserAndSessionRequest': {
                    'email': email,
                    'givenName': 'Test',
                    'familyName': 'User',
                    'clearTextPassword': password,
                    'tosAcceptedVersion': 1,
                },
                'turnstileToken': '0x4AAAAAAABkMYinukE8nz4OAAAAAX5i0WYAAABkMYinutqL8B5WQvRdYyQOJ1KqLh',
            }]
            
            headers = {
                'content-type': 'application/json',
                'next-action': '1',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Requested-With': 'XMLHttpRequest',
            }
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success') or 'token' in str(result):
                    self.log("  ✅ 注册提交成功")
                    return True
            
            self.log("  ❌ 注册提交失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ 注册提交异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 终极requests注册解决方案")
    print("=" * 50)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建注册器
        register = UltimateRequestsRegister(log_fn=print)
        
        # 执行注册
        result = register.register()
        
        # 输出结果
        print(f"\n📊 注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  Token: {result['token']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"ultimate_requests_register_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
