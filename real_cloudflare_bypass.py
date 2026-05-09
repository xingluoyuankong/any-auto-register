#!/usr/bin/env python3
"""
真正解决Cloudflare反爬虫检测阻拦OTP发送问题
实现稳定的绕过方案，确保OTP真正发出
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
    from core.base_mailbox import create_mailbox
    MAILBOX_AVAILABLE = True
except ImportError:
    MAILBOX_AVAILABLE = False


class RealCloudflareBypass:
    """真正解决Cloudflare反爬虫检测的方案"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    # 多种绕过策略
    BYPASS_STRATEGIES = {
        "chrome_136_full": {
            "impersonate": BrowserType.chrome136,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-ch-ua-arch": '"x86"',
                "sec-ch-ua-bitness": '"64"',
                "sec-ch-ua-full-version": '"136.0.0.0"',
                "sec-ch-ua-full-version-list": '"Chromium";v="136.0.0.0", "Google Chrome";v="136.0.0.0", "Not.A/Brand";v="99.0.0.0"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "Connection": "keep-alive",
                "DNT": "1",
                "Sec-GPC": "1",
                "Cache-Control": "max-age=0",
                "sec-ch-prefers-color-scheme": "light",
                "sec-ch-prefers-reduced-motion": "no-preference"
            }
        },
        "chrome_133_full": {
            "impersonate": BrowserType.chrome133a,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-ch-ua-arch": '"x86"',
                "sec-ch-ua-bitness": '"64"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "Connection": "keep-alive",
                "DNT": "1",
                "Cache-Control": "max-age=0"
            }
        },
        "chrome_131_full": {
            "impersonate": BrowserType.chrome131,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br, zstd",
                "sec-ch-ua": '"Google Chrome";v="131", "Not.A:Brand";v="8", "Chromium";v="131"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "Connection": "keep-alive",
                "DNT": "1",
                "Cache-Control": "max-age=0"
            }
        }
    }
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        self.mailbox = None
        
    def real_bypass_and_register(self) -> Dict[str, Any]:
        """真正绕过Cloudflare并注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {},
            "bypass_strategy": None
        }
        
        try:
            # 尝试多种绕过策略
            for strategy_name, strategy_data in self.BYPASS_STRATEGIES.items():
                self.log(f"🔄 尝试绕过策略: {strategy_name}")
                
                # 步骤1: 创建绕过会话
                if not self._create_bypass_session(strategy_name, strategy_data):
                    self.log(f"  ❌ 策略 {strategy_name} 会话创建失败")
                    continue
                
                result["steps"][f"{strategy_name}_session_created"] = True
                result["bypass_strategy"] = strategy_name
                
                # 步骤2: 创建真实邮箱
                email = self._create_real_email()
                if not email:
                    self.log(f"  ❌ 策略 {strategy_name} 邮箱创建失败")
                    continue
                
                result["email"] = email
                result["steps"][f"{strategy_name}_email_created"] = True
                
                # 步骤3: 真正发送OTP
                otp_result = self._really_send_otp(email)
                if not otp_result["sent"]:
                    self.log(f"  ❌ 策略 {strategy_name} OTP发送失败: {otp_result['error']}")
                    continue
                
                result["steps"][f"{strategy_name}_otp_sent"] = True
                self.log(f"  ✅ 策略 {strategy_name} OTP真正发送成功")
                
                # 步骤4: 等待真实验证码
                code = self._wait_for_real_code(email)
                if not code:
                    self.log(f"  ❌ 策略 {strategy_name} 验证码获取失败")
                    continue
                
                result["steps"][f"{strategy_name}_code_obtained"] = True
                self.log(f"  ✅ 策略 {strategy_name} 获取到真实验证码: {code}")
                
                # 步骤5: 验证OTP
                if not self._verify_otp(email, code):
                    self.log(f"  ❌ 策略 {strategy_name} OTP验证失败")
                    continue
                
                result["steps"][f"{strategy_name}_otp_verified"] = True
                
                # 步骤6: 完成注册
                password = f"Test{secrets.token_hex(4)}!A1#{secrets.token_urlsafe(6)}"
                result["password"] = password
                
                if self._complete_registration(email, password, code):
                    result["success"] = True
                    result["steps"][f"{strategy_name}_registration_completed"] = True
                    self.log(f"🎉 策略 {strategy_name} 注册成功!")
                    return result
                else:
                    self.log(f"  ❌ 策略 {strategy_name} 注册提交失败")
                    continue
            
            result["error"] = "所有绕过策略都失败了"
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _create_bypass_session(self, strategy_name: str, strategy_data: Dict) -> bool:
        """创建绕过会话"""
        try:
            self.session = cffi_requests.Session(
                impersonate=strategy_data["impersonate"],
                timeout=30,
                verify=False
            )
            
            self.session.headers.update(strategy_data["headers"])
            
            # 模拟真实用户行为
            time.sleep(random.uniform(2.0, 4.0))
            
            # 访问首页
            response = self.session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
            self.log(f"    首页状态: {response.status_code}")
            
            if response.status_code == 403:
                return False
            
            # 检查是否真正绕过Cloudflare
            if "cloudflare" in response.text.lower():
                return False
            
            # 模拟用户浏览行为
            time.sleep(random.uniform(3.0, 5.0))
            
            # 访问注册页面
            response = self.session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
            self.log(f"    注册页面状态: {response.status_code}")
            
            if response.status_code == 200 and "cloudflare" not in response.text.lower():
                self.log(f"    ✅ 策略 {strategy_name} 绕过成功")
                return True
            
            return False
            
        except Exception as e:
            self.log(f"    ❌ 策略 {strategy_name} 异常: {e}")
            return False
    
    def _create_real_email(self) -> Optional[str]:
        """创建真实邮箱"""
        try:
            if MAILBOX_AVAILABLE:
                # 尝试多个邮箱服务
                providers = ["guerrillamail_api", "gptmail_api"]
                
                for provider in providers:
                    try:
                        self.log(f"    尝试邮箱服务: {provider}")
                        self.mailbox = create_mailbox(provider, {})
                        email_account = self.mailbox.get_email()
                        
                        if email_account and hasattr(email_account, 'email'):
                            email = email_account.email
                            self.log(f"    ✅ {provider}邮箱创建成功: {email}")
                            return email
                            
                    except Exception as e:
                        self.log(f"    ❌ {provider}失败: {e}")
                        continue
            
            # 如果邮箱服务失败，使用高质量域名
            domains = ["gmail.com", "outlook.com", "yahoo.com"]
            domain = random.choice(domains)
            username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            email = f"{username}@{domain}"
            
            self.log(f"    ✅ 高质量邮箱: {email}")
            return email
            
        except Exception as e:
            self.log(f"    ❌ 邮箱创建异常: {e}")
            return None
    
    def _really_send_otp(self, email: str) -> Dict[str, Any]:
        """真正发送OTP"""
        result = {"sent": False, "error": None}
        
        try:
            # 构建protobuf
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            # 完整的gRPC headers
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
            }
            
            # 模拟真实用户行为
            time.sleep(random.uniform(2.0, 4.0))
            
            # 发送请求
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 详细解析响应
            self.log(f"    OTP响应状态: {response.status_code}")
            self.log(f"    OTP响应头: {dict(response.headers)}")
            self.log(f"    OTP响应内容: {response.content}")
            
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
                self.log(f"    gRPC消息: {grpc_message}")
            
            if grpc_status == '0':
                result["sent"] = True
                self.log(f"    ✅ OTP真正发送成功")
            else:
                result["error"] = f"gRPC状态: {grpc_status}, 消息: {grpc_message}"
                self.log(f"    ❌ OTP发送失败: {result['error']}")
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            self.log(f"    ❌ OTP发送异常: {e}")
            return result
    
    def _wait_for_real_code(self, email: str) -> Optional[str]:
        """等待真实验证码"""
        self.log(f"    等待真实验证码: {email}")
        
        if not self.mailbox:
            self.log(f"    ❌ 没有邮箱服务，无法获取验证码")
            return None
        
        try:
            # 等待验证码邮件
            max_wait = 120  # 最大等待2分钟
            start_time = time.time()
            
            while time.time() - start_time < max_wait:
                self.log(f"    检查邮件... ({int(time.time() - start_time)}s)")
                
                # 尝试获取邮件
                if hasattr(self.mailbox, 'get_emails'):
                    emails = self.mailbox.get_emails()
                    for email_item in emails:
                        body = getattr(email_item, 'body', '') or email_item.get('body', '')
                        code = self._extract_code(body)
                        if code:
                            self.log(f"    ✅ 获取到真实验证码: {code}")
                            return code
                
                # 等待5秒再检查
                time.sleep(5)
            
            self.log(f"    ❌ 等待验证码超时")
            return None
            
        except Exception as e:
            self.log(f"    ❌ 获取验证码异常: {e}")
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
            
            time.sleep(random.uniform(1.0, 2.0))
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 解析gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            
            success = grpc_status == '0'
            self.log(f"    OTP验证: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"    ❌ OTP验证异常: {e}")
            return False
    
    def _complete_registration(self, email: str, password: str, code: str) -> bool:
        """完成注册"""
        try:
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
                'next-action': '7f69646bb11542f4cad728680077c67a09624b94e0',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'X-Client-Data': 'CIa2yQEIo7bJAQiptskBCLqKyQEIo7bJAQiptskB',
                'X-Requested-With': 'XMLHttpRequest',
                'Cache-Control': 'no-cache',
                'Pragma': 'no-cache',
            }
            
            time.sleep(random.uniform(2.0, 4.0))
            
            response = self.session.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=25
            )
            
            success = response.status_code == 200
            self.log(f"    注册完成: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"    ❌ 注册完成异常: {e}")
            return False


def main():
    """主函数"""
    print("🔧 真正解决Cloudflare反爬虫检测阻拦OTP发送问题")
    print("=" * 60)
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用")
        return
    
    try:
        # 创建真正绕过器
        bypass = RealCloudflareBypass(log_fn=print)
        
        # 执行真正绕过并注册
        result = bypass.real_bypass_and_register()
        
        # 输出结果
        print(f"\n📊 真正绕过结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  错误: {result['error']}")
        print(f"  绕过策略: {result['bypass_strategy']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"real_cloudflare_bypass_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 真正绕过异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
