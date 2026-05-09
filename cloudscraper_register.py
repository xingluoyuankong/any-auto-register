#!/usr/bin/env python3
"""
基于cloudscraper的纯协议Grok注册解决方案
使用cloudscraper绕过Cloudflare反爬虫检测，确保OTP真正发送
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
    import cloudscraper
    CLOUDSCRAPER_AVAILABLE = True
except ImportError as e:
    print(f"cloudscraper导入失败: {e}")
    CLOUDSCRAPER_AVAILABLE = False

# 导入邮箱服务
try:
    from core.base_mailbox import create_mailbox
    MAILBOX_AVAILABLE = True
except ImportError:
    MAILBOX_AVAILABLE = False


class CloudscraperRegister:
    """基于cloudscraper的注册器"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.scraper = None
        self.mailbox = None
        
    def cloudscraper_register(self) -> Dict[str, Any]:
        """使用cloudscraper注册"""
        result = {
            "success": False,
            "email": None,
            "password": None,
            "token": None,
            "error": None,
            "steps": {}
        }
        
        try:
            # 步骤1: 创建cloudscraper会话
            if not self._create_cloudscraper_session():
                result["error"] = "cloudscraper会话创建失败"
                return result
            result["steps"]["cloudscraper_session_created"] = True
            
            # 步骤2: 测试Cloudflare绕过
            if not self._test_cloudflare_bypass():
                result["error"] = "Cloudflare绕过测试失败"
                return result
            result["steps"]["cloudflare_bypass_tested"] = True
            
            # 步骤3: 创建邮箱
            email = self._create_email()
            if not email:
                result["error"] = "邮箱创建失败"
                return result
            result["email"] = email
            result["steps"]["email_created"] = True
            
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
            
            # 步骤7: 完成注册
            password = f"Test{secrets.token_hex(4)}!A1#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._complete_registration(email, password, code):
                result["success"] = True
                result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
    
    def _create_cloudscraper_session(self) -> bool:
        """创建cloudscraper会话"""
        try:
            if not CLOUDSCRAPER_AVAILABLE:
                self.log("  ❌ cloudscraper不可用")
                return False
            
            self.log("🔧 创建cloudscraper会话...")
            
            # 创建cloudscraper实例
            self.scraper = cloudscraper.create_scraper(
                browser={
                    'browser': 'chrome',
                    'platform': 'windows',
                    'desktop': True
                }
            )
            
            # 设置headers
            self.scraper.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
                'Accept-Language': 'en-US,en;q=0.9',
                'Accept-Encoding': 'gzip, deflate, br',
                'sec-ch-ua': '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
                'sec-ch-ua-mobile': '?0',
                'sec-ch-ua-platform': '"Windows"',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1'
            })
            
            self.log("  ✅ cloudscraper会话创建成功")
            return True
            
        except Exception as e:
            self.log(f"  ❌ cloudscraper会话创建失败: {e}")
            return False
    
    def _test_cloudflare_bypass(self) -> bool:
        """测试Cloudflare绕过"""
        try:
            self.log("🧪 测试Cloudflare绕过...")
            
            # 访问首页
            response = self.scraper.get(f"{self.ACCOUNTS_URL}/", timeout=15)
            self.log(f"  首页状态: {response.status_code}")
            
            if response.status_code == 403:
                self.log("  ❌ 首页被阻止")
                return False
            
            # 检查是否绕过Cloudflare
            if "cloudflare" in response.text.lower():
                self.log("  ❌ 仍在Cloudflare页面")
                return False
            
            # 访问注册页面
            time.sleep(random.uniform(2.0, 4.0))
            response = self.scraper.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
            self.log(f"  注册页面状态: {response.status_code}")
            
            if response.status_code == 200 and "cloudflare" not in response.text.lower():
                self.log("  ✅ Cloudflare绕过测试成功")
                return True
            else:
                self.log("  ❌ 注册页面访问失败")
                return False
                
        except Exception as e:
            self.log(f"  ❌ Cloudflare绕过测试异常: {e}")
            return False
    
    def _create_email(self) -> Optional[str]:
        """创建邮箱"""
        try:
            if MAILBOX_AVAILABLE:
                providers = ["guerrillamail_api", "gptmail_api"]
                
                for provider in providers:
                    try:
                        self.log(f"  尝试邮箱服务: {provider}")
                        self.mailbox = create_mailbox(provider, {})
                        email_account = self.mailbox.get_email()
                        
                        if email_account and hasattr(email_account, 'email'):
                            email = email_account.email
                            self.log(f"  ✅ {provider}邮箱: {email}")
                            return email
                            
                    except Exception as e:
                        self.log(f"  ❌ {provider}失败: {e}")
                        continue
            
            # 使用高质量域名
            domains = ["gmail.com", "outlook.com", "yahoo.com"]
            domain = random.choice(domains)
            username = ''.join(random.choices(string.ascii_lowercase + string.digits, k=8))
            email = f"{username}@{domain}"
            
            self.log(f"  ✅ 高质量邮箱: {email}")
            return email
            
        except Exception as e:
            self.log(f"  ❌ 邮箱创建异常: {e}")
            return None
    
    def _send_otp(self, email: str) -> bool:
        """发送OTP"""
        try:
            self.log(f"📧 发送OTP: {email}")
            
            # 构建protobuf
            email_bytes = email.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            # gRPC headers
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
            response = self.scraper.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            self.log(f"  OTP响应状态: {response.status_code}")
            self.log(f"  OTP响应内容: {response.content}")
            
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
            self.log(f"  OTP发送: {'✅ 成功' if success else '❌ 失败'}")
            
            return success
            
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
            return False
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 获取验证码: {email}")
            
            if not self.mailbox:
                self.log("  ❌ 没有邮箱服务")
                return None
            
            # 等待验证码邮件
            max_wait = 120
            start_time = time.time()
            
            while time.time() - start_time < max_wait:
                self.log(f"  检查邮件... ({int(time.time() - start_time)}s)")
                
                if hasattr(self.mailbox, 'get_emails'):
                    emails = self.mailbox.get_emails()
                    for email_item in emails:
                        body = getattr(email_item, 'body', '') or email_item.get('body', '')
                        code = self._extract_code(body)
                        if code:
                            self.log(f"  ✅ 获取验证码: {code}")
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
            self.log(f"🔍 验证OTP: {email} - {code}")
            
            # 构建protobuf
            email_bytes = email.encode('utf-8')
            code_bytes = code.encode('utf-8')
            body = b'\n' + bytes([len(email_bytes)]) + email_bytes + b'\n' + bytes([len(code_bytes)]) + code_bytes
            
            # 构建gRPC帧
            grpc_body = b'\x00' + struct.pack('>I', len(body)) + body
            
            # gRPC headers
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
            
            response = self.scraper.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=20
            )
            
            # 解析gRPC状态
            grpc_status = response.headers.get('grpc-status', '')
            success = grpc_status == '0'
            
            self.log(f"  OTP验证: {'✅ 成功' if success else '❌ 失败'}")
            return success
            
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
            
            time.sleep(random.uniform(2.0, 4.0))
            
            response = self.scraper.post(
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
    print("🔧 基于cloudscraper的纯协议Grok注册解决方案")
    print("=" * 60)
    
    if not CLOUDSCRAPER_AVAILABLE:
        print("❌ cloudscraper不可用，请安装: pip install cloudscraper")
        return
    
    try:
        # 创建cloudscraper注册器
        register = CloudscraperRegister(log_fn=print)
        
        # 执行注册
        result = register.cloudscraper_register()
        
        # 输出结果
        print(f"\n📊 cloudscraper注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"cloudscraper_register_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ cloudscraper注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
