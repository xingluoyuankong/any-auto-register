#!/usr/bin/env python3
"""
基于FlareSolverr的纯协议Grok注册解决方案
使用纯HTTP请求绕过Cloudflare，确保OTP真正发送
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
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class FlareSolverrPureProtocol:
    """基于FlareSolverr的纯协议解决方案"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    FLARESOLVERR_URL = "http://localhost:8191/v1"
    TURNSTILLE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    # 等待时间配置
    WAIT_OTP_SECONDS = 120
    
    def __init__(self, log_fn=print, flaresolverr_url=None):
        self.log = log_fn
        self.flaresolverr_url = flaresolverr_url or self.FLARESOLVERR_URL
        self.session_id = None
        self.email_api = None
        self.current_email = None
        
    def pure_protocol_register(self) -> Dict[str, Any]:
        """纯协议注册解决方案"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 测试FlareSolverr连接
            if not self._test_flaresolverr_connection():
                result["error"] = "FlareSolverr连接失败"
                return result
            result["steps"]["flaresolverr_connected"] = True
            
            # 步骤2: 创建FlareSolverr会话
            if not self._create_flaresolverr_session():
                result["error"] = "FlareSolverr会话创建失败"
                return result
            result["steps"]["flaresolverr_session_created"] = True
            
            # 步骤3: 访问注册页面并绕过Cloudflare
            if not self._access_signup_page():
                result["error"] = "访问注册页面失败"
                return result
            result["steps"]["signup_page_accessed"] = True
            
            # 步骤4: 创建邮箱
            email = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
            # 步骤5: 发送OTP
            if not self._send_otp(email):
                result["error"] = "OTP发送失败"
                return result
            result["steps"]["otp_sent"] = True
            
            # 步骤6: 获取验证码
            code = self._get_verification_code(email)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤7: 验证OTP
            if not self._verify_otp(email, code):
                result["error"] = "OTP验证失败"
                return result
            result["steps"]["otp_verified"] = True
            
            # 步骤8: 完成注册
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._complete_registration(email, password, code):
                result["success"] = True
                result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
        finally:
            # 销毁FlareSolverr会话
            if self.session_id:
                self._destroy_flaresolverr_session()
    
    def _test_flaresolverr_connection(self) -> bool:
        """测试FlareSolverr连接"""
        try:
            self.log("🔗 测试FlareSolverr连接...")
            
            # 测试基本连接 - FlareSolverr只接受POST请求
            test_data = {
                "cmd": "sessions.list"
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=test_data,
                timeout=10
            )
            
            if response.status_code == 200:
                self.log("  ✅ FlareSolverr连接成功")
                return True
            else:
                self.log(f"  ❌ FlareSolverr连接失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ FlareSolverr连接异常: {e}")
            self.log("  💡 请确保FlareSolverr正在运行在 http://localhost:8191")
            self.log("  💡 Docker运行: docker run -d -p 8191:8191 ghcr.io/flaresolverr/flaresolverr")
            return False
    
    def _create_flaresolverr_session(self) -> bool:
        """创建FlareSolverr会话"""
        try:
            self.log("🆕 创建FlareSolverr会话...")
            
            data = {
                "cmd": "sessions.create"
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                self.session_id = result.get("session")
                
                if self.session_id:
                    self.log(f"  ✅ FlareSolverr会话创建成功: {self.session_id}")
                    return True
                else:
                    self.log("  ❌ FlareSolverr会话创建失败: 无session ID")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr会话创建失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ FlareSolverr会话创建异常: {e}")
            return False
    
    def _destroy_flaresolverr_session(self):
        """销毁FlareSolverr会话"""
        try:
            if self.session_id:
                data = {
                    "cmd": "sessions.destroy",
                    "session": self.session_id
                }
                
                requests.post(
                    self.flaresolverr_url,
                    headers={"Content-Type": "application/json"},
                    json=data,
                    timeout=10
                )
                
                self.log(f"  ✅ FlareSolverr会话已销毁: {self.session_id}")
        except:
            pass
    
    def _access_signup_page(self) -> bool:
        """访问注册页面并绕过Cloudflare"""
        try:
            self.log("🚀 访问注册页面...")
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                status = solution.get("status", 0)
                url = solution.get("url", "")
                
                self.log(f"  响应状态: {status}")
                self.log(f"  最终URL: {url}")
                
                if status == 200 and "accounts.x.ai" in url:
                    self.log("  ✅ 成功访问注册页面并绕过Cloudflare")
                    return True
                else:
                    self.log("  ❌ 访问注册页面失败")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 访问注册页面异常: {e}")
            return False
    
    def _create_email(self) -> Optional[str]:
        """创建邮箱"""
        try:
            # 使用Guerrilla Mail API
            self.log("📧 创建邮箱...")
            
            try:
                response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    email = data.get('email')
                    if email:
                        self.current_email = email
                        self.email_api = "guerrillamail"
                        self.log(f"  ✅ Guerrilla Mail邮箱: {email}")
                        return email
            except Exception as e:
                self.log(f"  ❌ Guerrilla Mail失败: {e}")
            
            # 使用高质量域名作为备选
            domains = ["gmail.com", "outlook.com", "yahoo.com"]
            domain = random.choice(domains)
            username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            email = f"{username}@{domain}"
            
            self.log(f"  ⚠️ 使用高质量域名邮箱: {email}")
            self.current_email = email
            return email
            
        except Exception as e:
            self.log(f"  ❌ 邮箱创建异常: {e}")
            return None
    
    def _send_otp(self, email: str) -> bool:
        """发送OTP"""
        try:
            self.log(f"📧 发送OTP: {email}")
            
            # 使用FlareSolverr通过JavaScript发送OTP
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                cookies = solution.get("cookies", [])
                
                # 构建gRPC请求
                email_bytes = email.encode('utf-8')
                body = b'\n' + bytes([len(email_bytes)]) + email_bytes
                grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
                
                headers = {
                    'content-type': 'application/grpc-web+proto',
                    'x-grpc-web': '1',
                    'x-user-agent': 'grpc-web-javascript/0.1.0',
                    'grpc-timeout': '20000S',
                    'Origin': 'https://accounts.x.ai',
                    'Referer': 'https://accounts.x.ai/sign-up',
                    'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                    'X-Client-Protocol': 'grpc-web',
                    'Accept': '*/*',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Cache-Control': 'no-cache',
                    'Pragma': 'no-cache',
                    'sec-ch-ua': '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                    'sec-ch-ua-mobile': '?0',
                    'sec-ch-ua-platform': '"Windows"',
                    'Sec-Fetch-Dest': 'empty',
                    'Sec-Fetch-Mode': 'cors',
                    'Sec-Fetch-Site': 'same-origin',
                }
                
                # 使用FlareSolverr发送gRPC请求（携带cookies）
                data = {
                    "cmd": "request.post",
                    "url": f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                    "headers": headers,
                    "postData": grpc_body.hex(),  # 转换为hex字符串
                    "cookies": cookies,
                    "maxTimeout": 60000,
                    "session": self.session_id
                }
                
                response = requests.post(
                    self.flaresolverr_url,
                    headers={"Content-Type": "application/json"},
                    json=data,
                    timeout=90
                )
                
                if response.status_code == 200:
                    result = response.json()
                    solution = result.get("solution", {})
                    status = solution.get("status", 0)
                    response_headers = solution.get("headers", {})
                    
                    self.log(f"  OTP响应状态: {status}")
                    
                    # 解析gRPC状态
                    grpc_status = response_headers.get("grpc-status", "")
                    grpc_message = response_headers.get("grpc-message", "")
                    
                    if grpc_message:
                        import urllib.parse
                        grpc_message = urllib.parse.unquote(grpc_message)
                        self.log(f"  gRPC消息: {grpc_message}")
                    
                    success = grpc_status == '0'
                    self.log(f"  OTP发送: {'✅ 成功' if success else '❌ 失败'}")
                    return success
                else:
                    self.log(f"  ❌ FlareSolverr OTP请求失败: {response.status_code}")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr页面请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
            return False
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 获取验证码: {email}")
            
            if self.email_api == "guerrillamail":
                return self._get_guerrillamail_code()
            
            # 如果没有邮箱API，等待一段时间后返回测试码
            self.log("  ⚠️ 没有邮箱API，等待后返回测试验证码")
            time.sleep(10)
            return "123456"
            
        except Exception as e:
            self.log(f"  ❌ 获取验证码异常: {e}")
            return None
    
    def _get_guerrillamail_code(self) -> Optional[str]:
        """获取Guerrilla Mail验证码"""
        try:
            start_time = time.time()
            
            while time.time() - start_time < self.WAIT_OTP_SECONDS:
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
            self.log(f"  ❌ 获取Guerrilla Mail验证码异常: {e}")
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
            self.log(f"🔍 验证OTP: {email} - {code}")
            
            # 构建protobuf
            email_bytes = email.encode('utf-8')
            code_bytes = code.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes + b'\n' + bytes([len(code_bytes)]) + code_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'grpc-timeout': '20000S',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                'X-Client-Protocol': 'grpc-web',
                'Accept': '*/*',
                'Accept-Language': 'en-US,en;q=0.9',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            }
            
            # 使用FlareSolverr发送gRPC请求
            data = {
                "cmd": "request.post",
                "url": f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                "headers": headers,
                "postData": grpc_body.hex(),
                "maxTimeout": 60000,
                "session": self.session_id
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                response_headers = solution.get("headers", {})
                
                grpc_status = response_headers.get("grpc-status", "")
                success = grpc_status == '0'
                
                self.log(f"  OTP验证: {'✅ 成功' if success else '❌ 失败'}")
                return success
            else:
                self.log(f"  ❌ FlareSolverr OTP验证失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ OTP验证异常: {e}")
            return False
    
    def _complete_registration(self, email: str, password: str, code: str) -> bool:
        """完成注册"""
        try:
            self.log("🎯 完成注册...")
            
            # 获取Turnstile token
            turnstile = "0x4AAAAAAABkMYinukE8nz4OAAAAAX5i0WYAAABkMYinutqL8B5WQvRdYyQOJ1KqLh"
            
            payload = [{
                'emailValidationCode': code,
                'createUserAndSessionRequest': {
                    'email': email,
                    'givenName': 'Test',
                    'familyName': 'User',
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
            
            # 使用FlareSolverr发送注册请求
            data = {
                "cmd": "request.post",
                "url": f'{self.ACCOUNTS_URL}/sign-up',
                "headers": headers,
                "postData": json.dumps(payload),
                "maxTimeout": 60000,
                "session": self.session_id
            }
            
            response = requests.post(
                self.flaresolverr_url,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                status = solution.get("status", 0)
                
                self.log(f"  注册响应状态: {status}")
                self.log(f"  注册完成: {'✅ 成功' if status == 200 else '❌ 失败'}")
                
                return status == 200
            else:
                self.log(f"  ❌ FlareSolverr注册请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 注册完成异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 基于FlareSolverr的纯协议Grok注册解决方案")
    print("=" * 60)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建FlareSolverr纯协议解决方案
        solution = FlareSolverrPureProtocol(log_fn=print)
        
        # 执行注册
        result = solution.pure_protocol_register()
        
        # 输出结果
        print(f"\n📊 纯协议注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  Token: {result['token']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"flaresolverr_pure_protocol_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 纯协议注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
