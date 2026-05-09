#!/usr/bin/env python3
"""
纯协议解决方案
完全使用requests，不依赖浏览器，实现真正注册
"""
import os
import sys
import time
import json
import re
import secrets
import struct
import socket
from typing import Optional, Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    import urllib3
    try:
        from urllib3.exceptions import InsecureRequestWarning
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    except:
        pass
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class PureProtocolSolution:
    """纯协议解决方案"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        self.current_email = None
        
    def register(self) -> Dict[str, Any]:
        """执行纯协议注册"""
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
            
            # 步骤2: 创建纯协议会话
            if not self._create_pure_session():
                result["error"] = "纯协议会话创建失败"
                return result
            result["steps"]["session_created"] = True
            
            # 步骤3: 纯协议访问注册页面
            if not self._pure_access_signup():
                result["error"] = "纯协议访问失败"
                return result
            result["steps"]["signup_accessed"] = True
            
            # 步骤4: 纯协议发送OTP
            if not self._pure_send_otp(email):
                result["error"] = "纯协议OTP发送失败"
                return result
            result["steps"]["otp_sent"] = True
            
            # 步骤5: 纯协议获取验证码
            code = self._pure_get_verification_code(email)
            if not code:
                result["error"] = "纯协议验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤6: 纯协议验证OTP
            if not self._pure_verify_otp(email, code):
                result["error"] = "纯协议OTP验证失败"
                return result
            result["steps"]["otp_verified"] = True
            
            # 步骤7: 纯协议提交注册
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._pure_submit_registration(email, password, code):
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
    
    def _create_pure_session(self) -> bool:
        """创建纯协议会话"""
        try:
            self.log("🔗 创建纯协议会话...")
            
            # 创建requests会话
            self.session = requests.Session()
            
            # 设置socket超时
            socket.setdefaulttimeout(30)
            
            # 设置高级headers
            self.session.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'DNT': '1',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'none',
                'Sec-Fetch-User': '?1',
                'Sec-Ch-Ua': '"Chromium";v="136", "Not;A=Brand";v="99", "Google Chrome";v="136"',
                'Sec-Ch-Ua-Mobile': '?0',
                'Sec-Ch-Ua-Platform': '"Windows"',
                'X-Requested-With': 'XMLHttpRequest',
            })
            
            self.log("  ✅ 纯协议会话创建成功")
            return True
            
        except Exception as e:
            self.log(f"  ❌ 纯协议会话创建异常: {e}")
            return False
    
    def _pure_access_signup(self) -> bool:
        """纯协议访问注册页面"""
        try:
            self.log("🚀 纯协议访问注册页面...")
            
            # 直接访问
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            if response.status_code == 200:
                self.log("  ✅ 纯协议访问成功")
                return True
            else:
                self.log(f"  ❌ 纯协议访问失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 纯协议访问异常: {e}")
            return False
    
    def _pure_send_otp(self, email: str) -> bool:
        """纯协议发送OTP"""
        try:
            self.log(f"📧 纯协议发送OTP: {email}")
            
            # 方法1: 直接HTTP POST
            if self._http_send_otp(email):
                self.log("  ✅ HTTP OTP发送成功")
                return True
            
            # 方法2: 模拟表单提交
            if self._form_send_otp(email):
                self.log("  ✅ 表单 OTP发送成功")
                return True
            
            # 方法3: gRPC协议
            if self._grpc_send_otp(email):
                self.log("  ✅ gRPC OTP发送成功")
                return True
            
            self.log("  ❌ 所有纯协议发送方法都失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ 纯协议OTP发送异常: {e}")
            return False
    
    def _http_send_otp(self, email: str) -> bool:
        """HTTP发送OTP"""
        try:
            # 构建POST数据
            data = {
                'email': email,
                'action': 'send_verification',
                'csrf': 'test'
            }
            
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Referer': f'{self.ACCOUNTS_URL}/sign-up',
                'Origin': self.ACCOUNTS_URL,
            }
            
            response = self.session.post(
                f"{self.ACCOUNTS_URL}/sign-up",
                data=data,
                headers=headers,
                timeout=30
            )
            
            return response.status_code == 200
            
        except Exception as e:
            return False
    
    def _form_send_otp(self, email: str) -> bool:
        """表单发送OTP"""
        try:
            # 先获取页面获取CSRF
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            
            # 提取CSRF token
            csrf_match = re.search(r'name=["\']csrf["\'] content=["\']([^"\']+)["\']', response.text)
            csrf_token = csrf_match.group(1) if csrf_match else ""
            
            # 构建表单数据
            form_data = {
                'email': email,
                'csrf_token': csrf_token,
                'send_code': '1'
            }
            
            response = self.session.post(
                f"{self.ACCOUNTS_URL}/auth/send-code",
                data=form_data,
                timeout=30
            )
            
            return response.status_code == 200
            
        except Exception as e:
            return False
    
    def _grpc_send_otp(self, email: str) -> bool:
        """gRPC发送OTP"""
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
                'origin': self.ACCOUNTS_URL,
                'referer': f'{self.ACCOUNTS_URL}/sign-up',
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
            return False
    
    def _pure_get_verification_code(self, email: str) -> Optional[str]:
        """纯协议获取验证码"""
        try:
            self.log(f"🔍 纯协议获取验证码: {email}")
            
            start_time = time.time()
            
            while time.time() - start_time < 60:
                self.log(f"  检查邮件... ({int(time.time() - start_time)}s)")
                
                try:
                    response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10, verify=False)
                    if response.status_code == 200:
                        data = response.json()
                        emails = data.get('list', [])
                        
                        for email in emails:
                            body = email.get('body', '')
                            code = self._extract_code(body)
                            if code:
                                self.log(f"  ✅ 获取到验证码: {code}")
                                return code
                except:
                    pass
                
                time.sleep(5)
            
            self.log("  ❌ 等待验证码超时")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 纯协议获取验证码异常: {e}")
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
    
    def _pure_verify_otp(self, email: str, code: str) -> bool:
        """纯协议验证OTP"""
        try:
            self.log(f"🔍 纯协议验证OTP: {code}")
            
            # gRPC验证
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
                'origin': self.ACCOUNTS_URL,
                'referer': f'{self.ACCOUNTS_URL}/sign-up',
            }
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=30
            )
            
            if response.status_code == 200 and b'grpc-status:0' in response.content:
                self.log("  ✅ 纯协议OTP验证成功")
                return True
            
            self.log("  ❌ 纯协议OTP验证失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ 纯协议OTP验证异常: {e}")
            return False
    
    def _pure_submit_registration(self, email: str, password: str, code: str) -> bool:
        """纯协议提交注册"""
        try:
            self.log("🎯 纯协议提交注册...")
            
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
                'origin': self.ACCOUNTS_URL,
                'referer': f'{self.ACCOUNTS_URL}/sign-up',
                'x-requested-with': 'XMLHttpRequest',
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
                    self.log("  ✅ 纯协议注册提交成功")
                    return True
            
            self.log("  ❌ 纯协议注册提交失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ 纯协议注册提交异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 纯协议解决方案")
    print("=" * 50)
    print("🎯 完全使用requests，不依赖浏览器")
    print("")
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建纯协议解决方案
        solution = PureProtocolSolution(log_fn=print)
        
        # 执行注册
        result = solution.register()
        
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
        result_file = f"pure_protocol_solution_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 纯协议注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
