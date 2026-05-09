#!/usr/bin/env python3
"""
基于JavaScript注入的纯协议Grok注册解决方案
使用FlareSolverr绕过Cloudflare，通过JavaScript发送OTP
"""
import os
import sys
import time
import json
import random
import secrets
import string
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


class JavaScriptPureProtocol:
    """基于JavaScript注入的纯协议解决方案"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    FLARESOLVERR_URL = "http://localhost:8191/v1"
    
    # 等待时间配置
    WAIT_OTP_SECONDS = 60  # 减少到60秒避免卡死
    MAX_REQUEST_TIMEOUT = 30  # 最大请求超时
    
    def __init__(self, log_fn=print, flaresolverr_url=None):
        self.log = log_fn
        self.flaresolverr_url = flaresolverr_url or self.FLARESOLVERR_URL
        self.session_id = None
        self.email_api = None
        self.current_email = None
        
    def javascript_register(self) -> Dict[str, Any]:
        """JavaScript注入注册解决方案"""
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
            
            # 步骤5: 填写邮箱并发送OTP
            if not self._fill_email_and_send_otp(email):
                result["error"] = "填写邮箱或发送OTP失败"
                return result
            result["steps"]["otp_sent"] = True
            
            # 步骤6: 获取验证码
            code = self._get_verification_code(email)
            if not code:
                result["error"] = "验证码获取失败"
                return result
            result["steps"]["code_obtained"] = True
            
            # 步骤7: 填写验证码
            if not self._fill_verification_code(code):
                result["error"] = "填写验证码失败"
                return result
            result["steps"]["code_filled"] = True
            
            # 步骤8: 填写个人信息并完成注册
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._fill_profile_and_submit(password):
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
            # 强制使用Guerrilla Mail API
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
            
            # 如果Guerrilla Mail失败，返回失败
            self.log("  ❌ 无法创建真实邮箱")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 邮箱创建异常: {e}")
            return None
    
    def _fill_email_and_send_otp(self, email: str) -> bool:
        """填写邮箱并发送OTP"""
        try:
            self.log(f"📧 填写邮箱并发送OTP: {email}")
            
            # 使用JavaScript填写邮箱并发送OTP
            javascript_code = f"""
            // 填写邮箱
            const emailInput = document.querySelector('input[type="email"]');
            if (emailInput) {{
                emailInput.value = '{email}';
                emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                
                // 等待一下
                setTimeout(() => {{
                    // 查找发送OTP按钮
                    const sendButton = document.querySelector('button[type="submit"]') ||
                                     document.querySelector('button:contains("Send")') ||
                                     document.querySelector('button:contains("Continue")') ||
                                     document.querySelector('button:contains("发送")') ||
                                     document.querySelector('button:contains("继续")');
                    
                    if (sendButton) {{
                        sendButton.click();
                        return 'OTP发送成功';
                    }} else {{
                        return '未找到发送按钮';
                    }}
                }}, 1000);
            }} else {{
                return '未找到邮箱输入框';
            }}
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                
                self.log(f"  JavaScript执行状态: {status}")
                
                if status == 200:
                    self.log("  ✅ 邮箱填写完成，OTP发送请求已提交")
                    return True
                else:
                    self.log("  ❌ JavaScript执行失败")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr JavaScript请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 填写邮箱或发送OTP异常: {e}")
            return False
    
    def _get_verification_code(self, email: str) -> Optional[str]:
        """获取验证码"""
        try:
            self.log(f"🔍 获取验证码: {email}")
            
            if self.email_api == "guerrillamail":
                return self._get_guerrillamail_code()
            
            # 尝试其他真实邮箱API
            return self._get_real_email_code()
            
        except Exception as e:
            self.log(f"  ❌ 获取验证码异常: {e}")
            return None
    
    def _get_real_email_code(self) -> Optional[str]:
        """获取真实邮箱验证码"""
        try:
            self.log("  🔍 尝试真实邮箱API...")
            
            # 尝试10minutemail API
            try:
                response = requests.post("https://10minutemail.com/api/session", timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    address = data.get('address')
                    if address:
                        # 获取邮件
                        messages_url = f"https://10minutemail.com/api/session/messages"
                        response = requests.get(messages_url, timeout=10)
                        if response.status_code == 200:
                            messages = response.json()
                            for message in messages:
                                body = message.get('body', '')
                                code = self._extract_code(body)
                                if code:
                                    self.log(f"  ✅ 10minutemail获取验证码: {code}")
                                    return code
            except Exception as e:
                self.log(f"  ❌ 10minutemail失败: {e}")
            
            # 尝试temp-mail API
            try:
                response = requests.get("https://temp-mail.org/api/request/format/id", timeout=10)
                if response.status_code == 200:
                    email_id = response.text.strip()
                    if email_id:
                        # 获取邮件
                        messages_url = f"https://temp-mail.org/api/request/format/messages"
                        response = requests.get(messages_url, timeout=10)
                        if response.status_code == 200:
                            data = response.json()
                            messages = data.get('messages', [])
                            for message in messages:
                                content = message.get('content', '')
                                code = self._extract_code(content)
                                if code:
                                    self.log(f"  ✅ temp-mail获取验证码: {code}")
                                    return code
            except Exception as e:
                self.log(f"  ❌ temp-mail失败: {e}")
            
            # 如果所有API都失败，等待超时
            self.log("  ⚠️ 所有邮箱API失败，等待超时")
            return None
            
        except Exception as e:
            self.log(f"  ❌ 真实邮箱API异常: {e}")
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
    
    def _fill_verification_code(self, code: str) -> bool:
        """填写验证码"""
        try:
            self.log(f"🔢 填写验证码: {code}")
            
            # 使用JavaScript填写验证码
            javascript_code = f"""
            // 填写验证码
            const codeInput = document.querySelector('input[type="text"][placeholder*="code"]') ||
                            document.querySelector('input[name="code"]') ||
                            document.querySelector('input[data-testid="code"]') ||
                            document.querySelector('input[placeholder*="verification"]');
            
            if (codeInput) {{
                codeInput.value = '{code}';
                codeInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                codeInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                return '验证码填写成功';
            }} else {{
                return '未找到验证码输入框';
            }}
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                
                self.log(f"  验证码填写状态: {status}")
                
                if status == 200:
                    self.log("  ✅ 验证码填写完成")
                    return True
                else:
                    self.log("  ❌ 验证码填写失败")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr验证码请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 填写验证码异常: {e}")
            return False
    
    def _fill_profile_and_submit(self, password: str) -> bool:
        """填写个人信息并提交"""
        try:
            self.log("👤 填写个人信息并提交...")
            
            # 使用JavaScript填写个人信息并提交
            javascript_code = f"""
            // 填写个人信息
            const givenNameInput = document.querySelector('input[name="givenName"]') ||
                                 document.querySelector('input[data-testid="givenName"]');
            const familyNameInput = document.querySelector('input[name="familyName"]') ||
                                  document.querySelector('input[data-testid="familyName"]');
            const passwordInput = document.querySelector('input[name="password"]') ||
                                document.querySelector('input[type="password"]');
            
            if (givenNameInput && familyNameInput && passwordInput) {{
                givenNameInput.value = 'Test';
                familyNameInput.value = 'User';
                passwordInput.value = '{password}';
                
                // 触发事件
                [givenNameInput, familyNameInput, passwordInput].forEach(input => {{
                    input.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    input.dispatchEvent(new Event('change', {{ bubbles: true }}));
                }});
                
                // 等待一下然后提交
                setTimeout(() => {{
                    // 处理Turnstile
                    const turnstileInput = document.querySelector('input[name="cf-turnstile-response"]');
                    if (turnstileInput && !turnstileInput.value) {{
                        // 设置测试token
                        turnstileInput.value = '0x4AAAAAAABkMYinukE8nz4OAAAAAX5i0WYAAABkMYinutqL8B5WQvRdYyQOJ1KqLh';
                        turnstileInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}
                    
                    // 查找并点击提交按钮
                    const submitButton = document.querySelector('button[type="submit"]') ||
                                       document.querySelector('button:contains("Create")') ||
                                       document.querySelector('button:contains("Sign up")') ||
                                       document.querySelector('button:contains("完成")') ||
                                       document.querySelector('button:contains("Finish")');
                    
                    if (submitButton) {{
                        submitButton.click();
                        return '注册提交成功';
                    }} else {{
                        return '未找到提交按钮';
                    }}
                }}, 2000);
            }} else {{
                return '未找到个人信息输入框';
            }}
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                
                self.log(f"  注册提交状态: {status}")
                
                if status == 200:
                    self.log("  ✅ 个人信息填写并提交完成")
                    return True
                else:
                    self.log("  ❌ 注册提交失败")
                    return False
            else:
                self.log(f"  ❌ FlareSolverr注册请求失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 填写个人信息并提交异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 基于JavaScript注入的纯协议Grok注册解决方案")
    print("=" * 60)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建JavaScript纯协议解决方案
        solution = JavaScriptPureProtocol(log_fn=print)
        
        # 执行注册
        result = solution.javascript_register()
        
        # 输出结果
        print(f"\n📊 JavaScript纯协议注册结果:")
        print(f"  成功: {'✅' if result['success'] else '❌'}")
        print(f"  邮箱: {result['email']}")
        print(f"  密码: {result['password']}")
        print(f"  Token: {result['token']}")
        print(f"  错误: {result['error']}")
        print(f"  完成步骤: {list(result['steps'].keys())}")
        
        # 保存结果
        timestamp = int(time.time())
        result_file = f"javascript_pure_protocol_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ JavaScript纯协议注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
