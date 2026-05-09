#!/usr/bin/env python3
"""
直接核心问题修复：专注于OTP发送和邮箱API
使用已验证成功的技术栈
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
    OPTIMIZED_EMAIL_AVAILABLE = True
except ImportError:
    OPTIMIZED_EMAIL_AVAILABLE = False


class DirectCoreFix:
    """直接核心问题修复器"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    # 已验证成功的指纹
    SUCCESS_FINGERPRINT = {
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
    }
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        self.email_service = None
        
    def direct_fix_and_register(self) -> Dict[str, Any]:
        """直接修复核心问题并注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 创建已验证成功的会话
            if not self._create_verified_session():
                result["error"] = "验证会话创建失败"
                return result
            result["steps"]["verified_session_created"] = True
            
            # 步骤2: 使用OptimizedEmailService
            email, email_token = self._use_optimized_email()
            if not email:
                result["error"] = "OptimizedEmailService失败"
                return result
            result["email"] = email
            result["steps"]["optimized_email_created"] = True
            
            # 步骤3: 发送OTP（已验证成功）
            if not self._send_verified_otp(email):
                result["error"] = "OTP发送失败"
                return result
            result["steps"]["verified_otp_sent"] = True
            
            # 步骤4: 获取验证码
            code = self._get_verification_code(email, email_token)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["verification_code_obtained"] = True
            
            # 步骤5: 验证OTP
            if not self._verify_otp(email, code):
                result["error"] = "OTP验证失败"
                return result
            result["steps"]["otp_verified"] = True
            
            # 步骤6: 完成注册
            password = f"Test{secrets.token_hex(4)}!A1#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._complete_registration(email, password, code):
                result["success"] = True
                result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _create_verified_session(self) -> bool:
        """创建已验证成功的会话"""
        self.log("🔒 创建已验证成功的会话...")
        
        try:
            # 使用已验证成功的指纹
            self.session = cffi_requests.Session(
                impersonate=self.SUCCESS_FINGERPRINT["impersonate"],
                timeout=30,
                verify=False
            )
            
            self.session.headers.update(self.SUCCESS_FINGERPRINT["headers"])
            
            # 访问首页
            time.sleep(random.uniform(1.0, 2.0))
            response = self.session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
            self.log(f"  首页状态: {response.status_code}")
            
            if response.status_code == 403:
                self.log("  ❌ 首页被阻止")
                return False
            
            # 访问注册页面
            time.sleep(random.uniform(2.0, 4.0))
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
            self.log(f"  注册页面状态: {response.status_code}")
            
            if response.status_code == 200:
                self.log("  ✅ 已验证会话创建成功")
                return True
            else:
                self.log(f"  ❌ 注册页面失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 会话创建异常: {e}")
            return False
    
    def _use_optimized_email(self) -> Tuple[Optional[str], Optional[str]]:
        """使用OptimizedEmailService"""
        self.log("📧 使用OptimizedEmailService...")
        
        try:
            if OPTIMIZED_EMAIL_AVAILABLE:
                self.email_service = OptimizedEmailService()
                email, token = self.email_service.get_email_and_token()
                if email and token:
                    self.log(f"  ✅ OptimizedEmailService成功: {email}")
                    return email, token
                else:
                    self.log("  ❌ OptimizedEmailService返回空值")
            else:
                self.log("  ❌ OptimizedEmailService不可用")
        except Exception as e:
            self.log(f"  ❌ OptimizedEmailService异常: {e}")
        
        return None, None
    
    def _send_verified_otp(self, email: str) -> bool:
        """发送已验证成功的OTP"""
        self.log(f"📧 发送已验证成功的OTP: {email}")
        
        try:
            # 使用已验证成功的protobuf格式
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            # 使用已验证成功的headers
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
            
            # 模拟真实用户行为
            time.sleep(random.uniform(1.0, 2.0))
            
            # 发送请求
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 解析gRPC状态（已验证成功的解析方法）
            grpc_status = response.headers.get('grpc-status', '')
            grpc_message = response.headers.get('grpc-message', '')
            
            # 从响应内容解析
            if not grpc_status and response.content:
                content_str = response.content.decode('utf-8', errors='ignore')
                if 'grpc-status:' in content_str:
                    status_match = re.search(r'grpc-status:(\d+)', content_str)
                    if status_match:
                        grpc_status = status_match.group(1)
                    
                    message_match = re.search(r'grpc-message:([^\r\n]*)', content_str)
                    if message_match:
                        grpc_message = message_match.group(1)
            
            if grpc_message:
                import urllib.parse
                grpc_message = urllib.parse.unquote(grpc_message)
                self.log(f"  gRPC消息: {grpc_message}")
            
            success = grpc_status == '0'
            self.log(f"  OTP发送: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
            return False
    
    def _get_verification_code(self, email: str, email_token: str) -> Optional[str]:
        """获取验证码"""
        self.log(f"🔍 获取验证码: {email}")
        
        try:
            if self.email_service and email_token:
                # 使用OptimizedEmailService的wait_for_verification_code方法
                code = self.email_service.wait_for_verification_code(email, email_token, timeout=120)
                if code:
                    self.log(f"  ✅ 获取验证码成功: {code}")
                    return code
                else:
                    self.log("  ❌ 获取验证码超时")
            else:
                self.log("  ❌ 邮箱服务或token不可用")
        except Exception as e:
            self.log(f"  ❌ 获取验证码异常: {e}")
        
        return None
    
    def _verify_otp(self, email: str, code: str) -> bool:
        """验证OTP"""
        self.log(f"🔍 验证OTP: {email} - {code}")
        
        try:
            # 构建protobuf
            email_bytes = email.encode('utf-8')
            code_bytes = code.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes + b'\n' + bytes([len(code_bytes)]) + code_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            # 使用已验证成功的headers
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
            
            # 模拟真实用户行为
            time.sleep(random.uniform(1.0, 2.0))
            
            # 发送请求
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 解析gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            grpc_message = response.headers.get('grpc-message', '')
            
            # 从响应内容解析
            if not grpc_status and response.content:
                content_str = response.content.decode('utf-8', errors='ignore')
                if 'grpc-status:' in content_str:
                    status_match = re.search(r'grpc-status:(\d+)', content_str)
                    if status_match:
                        grpc_status = status_match.group(1)
                    
                    message_match = re.search(r'grpc-message:([^\r\n]*)', content_str)
                    if message_match:
                        grpc_message = message_match.group(1)
            
            if grpc_message:
                import urllib.parse
                grpc_message = urllib.parse.unquote(grpc_message)
                self.log(f"  gRPC消息: {grpc_message}")
            
            success = grpc_status == '0'
            self.log(f"  OTP验证: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"  ❌ OTP验证异常: {e}")
            return False
    
    def _complete_registration(self, email: str, password: str, code: str) -> bool:
        """完成注册"""
        self.log("🎯 完成注册...")
        
        try:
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
            
            # 模拟真实用户行为
            time.sleep(random.uniform(2.0, 4.0))
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=25
            )
            
            self.log(f"  注册响应状态: {response.status_code}")
            self.log(f"  注册响应内容: {response.text[:200]}...")
            
            success = response.status_code == 200
            self.log(f"  注册完成: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"  ❌ 注册完成异常: {e}")
            return False


def main():
    """主函数"""
    print("🔧 直接核心问题修复：OTP发送 + 邮箱API")
    print("=" * 60)
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用")
        return
    
    try:
        # 创建直接核心问题修复器
        fixer = DirectCoreFix(log_fn=print)
        
        # 修复并注册
        result = fixer.direct_fix_and_register()
        
        # 输出结果
        print(f"\n📊 直接修复结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        if result['success']:
            timestamp = int(time.time())
            result_file = f"direct_core_fix_result_{timestamp}.json"
            with open(result_file, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2, ensure_ascii=False)
            print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 直接修复异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
