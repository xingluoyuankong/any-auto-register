#!/usr/bin/env python3
"""
调试OTP页面，查看是否有错误信息或验证码显示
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


class OTPPageDebugger:
    """OTP页面调试器"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    FLARESOLVERR_URL = "http://localhost:8191/v1"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session_id = None
        
    def debug_otp_process(self, email: str) -> bool:
        """调试OTP过程"""
        try:
            self.log(f"🔍 调试OTP过程: {email}")
            
            # 创建会话
            if not self._create_session():
                return False
            
            # 访问注册页面
            if not self._access_signup_page():
                return False
            
            # 步骤1: 检查页面初始状态
            self._check_page_state("初始状态")
            
            # 步骤2: 填写邮箱
            if not self._fill_email_debug(email):
                return False
            
            # 步骤3: 检查填写后状态
            self._check_page_state("填写邮箱后")
            
            # 步骤4: 尝试发送OTP
            if not self._send_otp_debug():
                return False
            
            # 步骤5: 检查发送后状态
            self._check_page_state("发送OTP后")
            
            # 步骤6: 查找验证码输入框
            self._find_code_inputs()
            
            # 步骤7: 查找错误信息
            self._find_error_messages()
            
            # 步骤8: 查找验证码显示
            self._find_code_display()
            
            return True
            
        except Exception as e:
            self.log(f"❌ 调试异常: {e}")
            return False
        finally:
            if self.session_id:
                self._destroy_session()
    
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
                if self.session_id:
                    self.log(f"✅ 会话创建成功: {self.session_id}")
                    return True
            return False
            
        except Exception as e:
            self.log(f"❌ 创建会话异常: {e}")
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
                if status == 200:
                    self.log("✅ 成功访问注册页面")
                    return True
            return False
            
        except Exception as e:
            self.log(f"❌ 访问页面异常: {e}")
            return False
    
    def _check_page_state(self, state_name: str):
        """检查页面状态"""
        try:
            self.log(f"🔍 检查页面状态: {state_name}")
            
            javascript_code = """
            // 获取页面信息
            const pageInfo = {
                title: document.title,
                url: window.location.href,
                emailInputs: document.querySelectorAll('input[type="email"]').length,
                textInputs: document.querySelectorAll('input[type="text"]').length,
                buttons: document.querySelectorAll('button').length,
                forms: document.querySelectorAll('form').length,
                visibleText: document.body.innerText.substring(0, 500)
            };
            
            // 查找邮箱输入框的值
            const emailInput = document.querySelector('input[type="email"]');
            if (emailInput) {
                pageInfo.emailValue = emailInput.value;
            }
            
            // 查找所有按钮的文本
            const buttons = Array.from(document.querySelectorAll('button'));
            pageInfo.buttonTexts = buttons.map(btn => btn.textContent.trim()).filter(text => text);
            
            return JSON.stringify(pageInfo, null, 2);
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                js_result = solution.get("solution", "")
                
                try:
                    if isinstance(js_result, dict):
                        page_info = js_result
                    else:
                        page_info = json.loads(js_result)
                    self.log(f"  标题: {page_info.get('title', 'N/A')}")
                    self.log(f"  URL: {page_info.get('url', 'N/A')}")
                    self.log(f"  邮箱输入框: {page_info.get('emailInputs', 0)}")
                    self.log(f"  文本输入框: {page_info.get('textInputs', 0)}")
                    self.log(f"  按钮: {page_info.get('buttons', 0)}")
                    self.log(f"  表单: {page_info.get('forms', 0)}")
                    
                    if page_info.get('emailValue'):
                        self.log(f"  邮箱值: {page_info['emailValue']}")
                    
                    button_texts = page_info.get('buttonTexts', [])
                    if button_texts:
                        self.log(f"  按钮文本: {button_texts}")
                    
                    visible_text = page_info.get('visibleText', '')
                    if visible_text:
                        self.log(f"  可见文本: {visible_text[:200]}...")
                        
                except json.JSONDecodeError:
                    self.log(f"  JavaScript结果: {js_result}")
            
        except Exception as e:
            self.log(f"❌ 检查页面状态异常: {e}")
    
    def _fill_email_debug(self, email: str) -> bool:
        """填写邮箱并调试"""
        try:
            self.log(f"📧 填写邮箱: {email}")
            
            javascript_code = f"""
            // 填写邮箱
            const emailInput = document.querySelector('input[type="email"]');
            if (emailInput) {{
                emailInput.value = '{email}';
                emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                emailInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                emailInput.dispatchEvent(new Event('blur', {{ bubbles: true }}));
                return '邮箱填写成功';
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
                self.FLARESOLVERR_URL,
                headers={"Content-Type": "application/json"},
                json=data,
                timeout=90
            )
            
            if response.status_code == 200:
                result = response.json()
                solution = result.get("solution", {})
                js_result = solution.get("solution", "")
                self.log(f"  结果: {js_result}")
                return "成功" in js_result
            
            return False
            
        except Exception as e:
            self.log(f"❌ 填写邮箱异常: {e}")
            return False
    
    def _send_otp_debug(self) -> bool:
        """发送OTP并调试"""
        try:
            self.log("📧 发送OTP...")
            
            javascript_code = """
            // 查找并点击发送按钮
            const buttons = document.querySelectorAll('button');
            let clickedButton = null;
            
            for (let button of buttons) {
                const text = button.textContent.toLowerCase();
                if (text.includes('send') || text.includes('continue') || text.includes('next') || text.includes('发送') || text.includes('继续')) {
                    button.click();
                    clickedButton = button.textContent.trim();
                    break;
                }
            }
            
            if (clickedButton) {
                return `点击了按钮: ${clickedButton}`;
            } else {
                return '未找到发送按钮';
            }
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                js_result = solution.get("solution", "")
                self.log(f"  结果: {js_result}")
                return "点击了按钮" in js_result
            
            return False
            
        except Exception as e:
            self.log(f"❌ 发送OTP异常: {e}")
            return False
    
    def _find_code_inputs(self):
        """查找验证码输入框"""
        try:
            self.log("🔍 查找验证码输入框...")
            
            javascript_code = """
            // 查找验证码输入框
            const codeInputs = [];
            
            // 查找各种可能的验证码输入框
            const selectors = [
                'input[type="text"][placeholder*="code"]',
                'input[name="code"]',
                'input[data-testid="code"]',
                'input[placeholder*="verification"]',
                'input[maxlength="6"]',
                'input[maxlength="4"]',
                'input[type="text"]:not([placeholder*="email"])'
            ];
            
            selectors.forEach(selector => {
                const inputs = document.querySelectorAll(selector);
                inputs.forEach(input => {
                    codeInputs.push({
                        selector: selector,
                        placeholder: input.placeholder || '',
                        name: input.name || '',
                        value: input.value || '',
                        visible: input.offsetWidth > 0 && input.offsetHeight > 0
                    });
                });
            });
            
            return JSON.stringify(codeInputs, null, 2);
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                js_result = solution.get("solution", "")
                
                try:
                    code_inputs = json.loads(js_result)
                    if code_inputs:
                        self.log(f"  找到 {len(code_inputs)} 个可能的验证码输入框:")
                        for inp in code_inputs:
                            self.log(f"    - {inp['selector']}: placeholder='{inp['placeholder']}', name='{inp['name']}', visible={inp['visible']}")
                    else:
                        self.log("  未找到验证码输入框")
                except json.JSONDecodeError:
                    self.log(f"  JavaScript结果: {js_result}")
            
        except Exception as e:
            self.log(f"❌ 查找验证码输入框异常: {e}")
    
    def _find_error_messages(self):
        """查找错误信息"""
        try:
            self.log("🔍 查找错误信息...")
            
            javascript_code = """
            // 查找错误信息
            const errorElements = [];
            
            // 查找各种可能的错误元素
            const errorSelectors = [
                '.error',
                '.alert',
                '.message',
                '[role="alert"]',
                '.error-message',
                '.alert-error',
                '.notification',
                '.toast'
            ];
            
            errorSelectors.forEach(selector => {
                const elements = document.querySelectorAll(selector);
                elements.forEach(element => {
                    const text = element.textContent.trim();
                    if (text && (text.toLowerCase().includes('error') || text.toLowerCase().includes('错误') || text.toLowerCase().includes('failed'))) {
                        errorElements.push({
                            selector: selector,
                            text: text,
                            className: element.className,
                            visible: element.offsetWidth > 0 && element.offsetHeight > 0
                        });
                    }
                });
            });
            
            // 查找包含错误关键词的文本
            const allElements = document.querySelectorAll('*');
            allElements.forEach(element => {
                const text = element.textContent.trim();
                if (text && text.length < 200 && (text.toLowerCase().includes('invalid') || text.toLowerCase().includes('失败') || text.toLowerCase().includes('unable'))) {
                    errorElements.push({
                        selector: element.tagName.toLowerCase(),
                        text: text,
                        className: element.className,
                        visible: element.offsetWidth > 0 && element.offsetHeight > 0
                    });
                }
            });
            
            return JSON.stringify(errorElements, null, 2);
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                js_result = solution.get("solution", "")
                
                try:
                    error_elements = json.loads(js_result)
                    if error_elements:
                        self.log(f"  找到 {len(error_elements)} 个可能的错误信息:")
                        for elem in error_elements:
                            self.log(f"    - {elem['selector']}: {elem['text']}")
                    else:
                        self.log("  未找到错误信息")
                except json.JSONDecodeError:
                    self.log(f"  JavaScript结果: {js_result}")
            
        except Exception as e:
            self.log(f"❌ 查找错误信息异常: {e}")
    
    def _find_code_display(self):
        """查找验证码显示"""
        try:
            self.log("🔍 查找验证码显示...")
            
            javascript_code = """
            // 查找可能显示验证码的地方
            const codeDisplays = [];
            
            // 查找包含6位数字的文本
            const allElements = document.querySelectorAll('*');
            allElements.forEach(element => {
                const text = element.textContent.trim();
                const codePattern = /\\b\\d{4,6}\\b/g;
                const matches = text.match(codePattern);
                
                if (matches && matches.length > 0) {
                    codeDisplays.push({
                        element: element.tagName.toLowerCase(),
                        text: text,
                        codes: matches,
                        className: element.className,
                        visible: element.offsetWidth > 0 && element.offsetHeight > 0
                    });
                }
            });
            
            return JSON.stringify(codeDisplays, null, 2);
            """
            
            data = {
                "cmd": "request.get",
                "url": f"{self.ACCOUNTS_URL}/sign-up",
                "maxTimeout": 60000,
                "session": self.session_id,
                "javascript": javascript_code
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
                js_result = solution.get("solution", "")
                
                try:
                    code_displays = json.loads(js_result)
                    if code_displays:
                        self.log(f"  找到 {len(code_displays)} 个可能显示验证码的地方:")
                        for display in code_displays:
                            self.log(f"    - {display['element']}: {display['codes']}")
                    else:
                        self.log("  未找到验证码显示")
                except json.JSONDecodeError:
                    self.log(f"  JavaScript结果: {js_result}")
            
        except Exception as e:
            self.log(f"❌ 查找验证码显示异常: {e}")


def main():
    """主函数"""
    print("🔍 调试OTP页面")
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
        
        # 创建调试器
        debugger = OTPPageDebugger(log_fn=print)
        
        # 调试OTP过程
        debugger.debug_otp_process(email)
        
    except Exception as e:
        print(f"❌ 调试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
