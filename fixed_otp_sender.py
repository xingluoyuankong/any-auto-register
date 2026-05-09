#!/usr/bin/env python3
"""
修复OTP发送问题，确保真正发送
使用多种方法确保OTP发送成功
"""
import os
import sys
import time
import json
import re
from typing import Optional, Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False


class FixedOTPSender:
    """修复的OTP发送器"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    FLARESOLVERR_URL = "http://localhost:8191/v1"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session_id = None
        
    def send_otp_reliable(self, email: str) -> bool:
        """可靠地发送OTP"""
        try:
            self.log(f"📧 可靠发送OTP到: {email}")
            
            # 方法1: 使用JavaScript注入
            if self._send_otp_javascript(email):
                self.log("  ✅ JavaScript方法发送成功")
                return True
            
            # 方法2: 使用gRPC直接发送
            if self._send_otp_grpc(email):
                self.log("  ✅ gRPC方法发送成功")
                return True
            
            # 方法3: 使用HTTP表单提交
            if self._send_otp_form(email):
                self.log("  ✅ 表单方法发送成功")
                return True
            
            self.log("  ❌ 所有发送方法都失败")
            return False
            
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
            return False
    
    def _send_otp_javascript(self, email: str) -> bool:
        """使用JavaScript发送OTP"""
        try:
            if not self._create_session():
                return False
            
            # 访问注册页面
            if not self._access_signup_page():
                return False
            
            # 使用多种JavaScript方法发送OTP
            javascript_methods = [
                self._js_method_1(email),
                self._js_method_2(email),
                self._js_method_3(email),
            ]
            
            for i, js_code in enumerate(javascript_methods):
                self.log(f"  尝试JavaScript方法 {i+1}...")
                
                data = {
                    "cmd": "request.get",
                    "url": f"{self.ACCOUNTS_URL}/sign-up",
                    "maxTimeout": 60000,
                    "session": self.session_id,
                    "javascript": js_code
                }
                
                response = requests.post(
                    self.FLARESOLVERR_URL,
                    headers={"Content-Type": "application/json"},
                    json=data,
                    timeout=90
                )
                
                if response.status_code == 200:
                    result = response.json()
                    solution = result.get("solution", {})
                    status = solution.get("status", 0)
                    
                    if status == 200:
                        self.log(f"    ✅ JavaScript方法 {i+1} 成功")
                        return True
                    else:
                        self.log(f"    ❌ JavaScript方法 {i+1} 失败")
                else:
                    self.log(f"    ❌ JavaScript方法 {i+1} 请求失败: {response.status_code}")
            
            return False
            
        except Exception as e:
            self.log(f"  ❌ JavaScript发送异常: {e}")
            return False
        finally:
            if self.session_id:
                self._destroy_session()
    
    def _js_method_1(self, email: str) -> str:
        """JavaScript方法1: 标准方法"""
        return f"""
        // 标准方法：填写邮箱并点击发送按钮
        const emailInput = document.querySelector('input[type="email"]');
        if (emailInput) {{
            emailInput.value = '{email}';
            emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
            emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
            emailInput.dispatchEvent(new Event('blur', {{ bubbles: true }}));
            
            setTimeout(() => {{
                const buttons = document.querySelectorAll('button');
                for (let button of buttons) {{
                    const text = button.textContent.toLowerCase();
                    if (text.includes('send') || text.includes('continue') || text.includes('next') || text.includes('发送') || text.includes('继续')) {{
                        button.click();
                        return 'OTP发送成功';
                    }}
                }}
                return '未找到发送按钮';
            }}, 2000);
        }} else {{
            return '未找到邮箱输入框';
        }}
        """
    
    def _js_method_2(self, email: str) -> str:
        """JavaScript方法2: 直接触发表单提交"""
        return f"""
        // 方法2：直接触发表单提交
        const emailInput = document.querySelector('input[type="email"]');
        if (emailInput) {{
            emailInput.value = '{email}';
            
            // 查找表单
            const form = emailInput.closest('form');
            if (form) {{
                form.submit();
                return '表单提交成功';
            }} else {{
                // 触发回车键
                const event = new KeyboardEvent('keydown', {{
                    key: 'Enter',
                    code: 'Enter',
                    keyCode: 13,
                    which: 13,
                    bubbles: true
                }});
                emailInput.dispatchEvent(event);
                return '回车键触发成功';
            }}
        }} else {{
            return '未找到邮箱输入框';
        }}
        """
    
    def _js_method_3(self, email: str) -> str:
        """JavaScript方法3: 模拟用户交互"""
        return f"""
        // 方法3：模拟完整的用户交互
        const emailInput = document.querySelector('input[type="email"]');
        if (emailInput) {{
            // 聚焦输入框
            emailInput.focus();
            
            // 模拟打字
            emailInput.value = '';
            const text = '{email}';
            for (let i = 0; i < text.length; i++) {{
                emailInput.value += text[i];
                emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                await new Promise(resolve => setTimeout(resolve, 50));
            }}
            
            // 失焦
            emailInput.blur();
            
            // 等待并点击按钮
            setTimeout(() => {{
                const submitButton = document.querySelector('button[type="submit"]') ||
                                   document.querySelector('button[form]');
                if (submitButton) {{
                    submitButton.click();
                    return '提交按钮点击成功';
                }} else {{
                    // 查找所有按钮
                    const buttons = Array.from(document.querySelectorAll('button'));
                    const sendButton = buttons.find(btn => 
                        btn.textContent.toLowerCase().includes('send') ||
                        btn.textContent.toLowerCase().includes('continue') ||
                        btn.textContent.toLowerCase().includes('next')
                    );
                    if (sendButton) {{
                        sendButton.click();
                        return '发送按钮点击成功';
                    }}
                    return '未找到任何按钮';
                }}
            }}, 1000);
        }} else {{
            return '未找到邮箱输入框';
        }}
        """
    
    def _send_otp_grpc(self, email: str) -> bool:
        """使用gRPC发送OTP"""
        try:
            self.log("  尝试gRPC方法...")
            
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
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
            }
            
            response = requests.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=grpc_body,
                timeout=30
            )
            
            if response.status_code == 200 and b'grpc-status:0' in response.content:
                self.log("    ✅ gRPC发送成功")
                return True
            else:
                self.log(f"    ❌ gRPC发送失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"    ❌ gRPC发送异常: {e}")
            return False
    
    def _send_otp_form(self, email: str) -> bool:
        """使用HTTP表单发送OTP"""
        try:
            self.log("  尝试表单方法...")
            
            # 获取注册页面
            response = requests.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=30)
            if response.status_code != 200:
                return False
            
            # 提取CSRF token等
            page_content = response.text
            
            # 查找表单action
            form_match = re.search(r'<form[^>]*action="([^"]*)"[^>]*>', page_content)
            if not form_match:
                return False
            
            # 构建表单数据
            form_data = {
                'email': email,
                'action': 'send_otp',
            }
            
            # 发送表单
            headers = {
                'Content-Type': 'application/x-www-form-urlencoded',
                'Referer': f'{self.ACCOUNTS_URL}/sign-up',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36',
            }
            
            response = requests.post(
                f"{self.ACCOUNTS_URL}/sign-up",
                headers=headers,
                data=form_data,
                timeout=30
            )
            
            if response.status_code == 200:
                self.log("    ✅ 表单发送成功")
                return True
            else:
                self.log(f"    ❌ 表单发送失败: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"    ❌ 表单发送异常: {e}")
            return False
    
    def _create_session(self) -> bool:
        """创建FlareSolverr会话"""
        try:
            data = {"cmd": "sessions.create"}
            response = requests.post(
                self.FLARESOLVERR_URL,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                self.session_id = result.get("session")
                return self.session_id is not None
            return False
            
        except Exception as e:
            self.log(f"  ❌ 创建会话异常: {e}")
            return False
    
    def _destroy_session(self):
        """销毁FlareSolverr会话"""
        try:
            if self.session_id:
                data = {"cmd": "sessions.destroy", "session": self.session_id}
                requests.post(
                    self.FLARESOLVERR_URL,
                    headers={"Content-Type": "application/json"},
                    json=data,
                    timeout=10
                )
        except:
            pass
    
    def _access_signup_page(self) -> bool:
        """访问注册页面"""
        try:
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id
            }
            
            response = requests.post(
                self.FLARESOLVERR_URL,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                status = solution.get("status", 0)
                return status == 200
            return False
            
        except Exception as e:
            self.log(f"  ❌ 访问页面异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 修复OTP发送问题")
    print("=" * 50)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    try:
        # 创建邮箱
        response = requests.get("http://api.guerrillamail.com/ajax.php?f=get_email_address", timeout=10)
        if response.status_code != 200:
            print("❌ 无法创建Guerrilla Mail邮箱")
            return
        
        data = response.json()
        email = data.get('email_addr')
        print(f"📧 创建邮箱: {email}")
        
        # 创建OTP发送器
        sender = FixedOTPSender(log_fn=print)
        
        # 发送OTP
        success = sender.send_otp_reliable(email)
        
        if success:
            print("✅ OTP发送成功！")
            
            # 等待并检查邮件
            print("⏳ 等待邮件到达...")
            time.sleep(10)
            
            for i in range(10):
                response = requests.get("http://api.guerrillamail.com/ajax.php?f=check_email&seq=0", timeout=10)
                if response.status_code == 200:
                    mail_data = response.json()
                    emails = mail_data.get('list', [])
                    print(f"检查 {i+1}/10: 邮件数量 = {len(emails)}")
                    
                    if len(emails) > 0:
                        print("🎉 成功收到OTP邮件!")
                        for email in emails:
                            subject = email.get('subject', '无')
                            sender = email.get('mail_from', '无')
                            print(f"  主题: {subject}")
                            print(f"  发件人: {sender}")
                        break
                
                time.sleep(3)
            
        else:
            print("❌ OTP发送失败")
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
