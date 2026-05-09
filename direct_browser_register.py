#!/usr/bin/env python3
"""
直接浏览器注册解决方案
不依赖FlareSolverr，直接使用浏览器获取真实验证码
"""
import os
import sys
import time
import json
import re
import secrets
from typing import Optional, Dict, Any

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.common.exceptions import TimeoutException, NoSuchElementException
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


class DirectBrowserRegister:
    """直接浏览器注册解决方案"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.driver = None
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
            
            # 步骤2: 启动浏览器
            if not self._start_browser():
                result["error"] = "浏览器启动失败"
                return result
            result["steps"]["browser_started"] = True
            
            # 步骤3: 访问注册页面
            if not self._access_signup():
                result["error"] = "访问注册页面失败"
                return result
            result["steps"]["signup_accessed"] = True
            
            # 步骤4: 填写邮箱并发送OTP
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
            
            # 步骤6: 填写验证码
            if not self._fill_code(code):
                result["error"] = "验证码填写失败"
                return result
            result["steps"]["code_filled"] = True
            
            # 步骤7: 填写个人信息并提交
            password = f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"
            result["password"] = password
            
            if self._submit_registration(password):
                result["success"] = True
                result["steps"]["registration_completed"] = True
            
            return result
            
        except Exception as e:
            result["error"] = str(e)
            return result
        finally:
            if self.driver:
                self.driver.quit()
    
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
    
    def _start_browser(self) -> bool:
        """启动浏览器"""
        try:
            self.log("🚀 启动浏览器...")
            
            if not SELENIUM_AVAILABLE:
                self.log("  ❌ Selenium不可用")
                return False
            
            # 配置Chrome选项 - 更强的反检测
            chrome_options = Options()
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-blink-features=AutomationControlled")
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--disable-plugins")
            chrome_options.add_argument("--disable-images")
            chrome_options.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36")
            chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
            chrome_options.add_experimental_option('useAutomationExtension', False)
            
            # 启动浏览器
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            self.log("  ✅ 浏览器启动成功")
            return True
            
        except Exception as e:
            self.log(f"  ❌ 浏览器启动异常: {e}")
            return False
    
    def _access_signup(self) -> bool:
        """访问注册页面"""
        try:
            self.log("🔗 访问注册页面...")
            
            self.driver.get(f"{self.ACCOUNTS_URL}/sign-up")
            time.sleep(3)
            
            # 检查是否成功访问
            if "accounts.x.ai" in self.driver.current_url.lower():
                self.log("  ✅ 成功访问注册页面")
                return True
            else:
                self.log("  ❌ 访问注册页面失败")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 访问注册页面异常: {e}")
            return False
    
    def _send_otp(self, email: str) -> bool:
        """发送OTP"""
        try:
            self.log(f"📧 发送OTP: {email}")
            
            # 等待邮箱输入框
            wait = WebDriverWait(self.driver, 10)
            email_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[type='email']")))
            
            # 填写邮箱
            email_input.clear()
            email_input.send_keys(email)
            time.sleep(1)
            
            # 查找并点击发送按钮
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            send_button = None
            
            for button in buttons:
                text = button.text.lower()
                if any(keyword in text for keyword in ["send", "continue", "next", "发送", "继续"]):
                    send_button = button
                    break
            
            if send_button:
                send_button.click()
                self.log("  ✅ OTP发送请求已提交")
                time.sleep(3)
                return True
            else:
                self.log("  ❌ 未找到发送按钮")
                return False
                
        except Exception as e:
            self.log(f"  ❌ OTP发送异常: {e}")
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
    
    def _fill_code(self, code: str) -> bool:
        """填写验证码"""
        try:
            self.log(f"🔢 填写验证码: {code}")
            
            # 等待验证码输入框
            wait = WebDriverWait(self.driver, 10)
            
            # 尝试多种可能的验证码输入框
            code_input = None
            selectors = [
                "input[type='text'][placeholder*='code']",
                "input[name='code']",
                "input[data-testid='code']",
                "input[placeholder*='verification']",
                "input[maxlength='6']"
            ]
            
            for selector in selectors:
                try:
                    code_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                    break
                except TimeoutException:
                    continue
            
            if code_input:
                code_input.clear()
                code_input.send_keys(code)
                time.sleep(1)
                self.log("  ✅ 验证码填写完成")
                return True
            else:
                self.log("  ❌ 未找到验证码输入框")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 填写验证码异常: {e}")
            return False
    
    def _submit_registration(self, password: str) -> bool:
        """提交注册"""
        try:
            self.log("🎯 提交注册...")
            
            # 等待个人信息输入框
            wait = WebDriverWait(self.driver, 10)
            
            # 填写名字
            try:
                given_name_input = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='givenName'], input[data-testid='givenName'], input[placeholder*='first']")))
                given_name_input.clear()
                given_name_input.send_keys("Test")
            except TimeoutException:
                self.log("  ⚠️ 未找到名字输入框")
            
            # 填写姓氏
            try:
                family_name_input = self.driver.find_element(By.CSS_SELECTOR, "input[name='familyName'], input[data-testid='familyName'], input[placeholder*='last']")
                family_name_input.clear()
                family_name_input.send_keys("User")
            except NoSuchElementException:
                self.log("  ⚠️ 未找到姓氏输入框")
            
            # 填写密码
            try:
                password_input = self.driver.find_element(By.CSS_SELECTOR, "input[name='password'], input[type='password']")
                password_input.clear()
                password_input.send_keys(password)
            except NoSuchElementException:
                self.log("  ⚠️ 未找到密码输入框")
            
            time.sleep(2)
            
            # 处理Turnstile
            try:
                turnstile_input = self.driver.find_element(By.CSS_SELECTOR, "input[name='cf-turnstile-response']")
                if turnstile_input and not turnstile_input.get_attribute('value'):
                    self.driver.execute_script("arguments[0].value = '0x4AAAAAAABkMYinukE8nz4OAAAAAX5i0WYAAABkMYinutqL8B5WQvRdYyQOJ1KqLh';", turnstile_input)
            except NoSuchElementException:
                pass
            
            # 查找并点击提交按钮
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            submit_button = None
            
            for button in buttons:
                text = button.text.lower()
                if any(keyword in text for keyword in ["create", "sign up", "register", "完成", "注册"]):
                    submit_button = button
                    break
            
            if submit_button:
                submit_button.click()
                self.log("  ✅ 注册提交完成")
                time.sleep(5)
                return True
            else:
                self.log("  ❌ 未找到提交按钮")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 注册提交异常: {e}")
            return False


def main():
    """主函数"""
    print("🔥 直接浏览器注册解决方案")
    print("=" * 50)
    
    if not REQUESTS_AVAILABLE:
        print("❌ requests不可用")
        return
    
    if not SELENIUM_AVAILABLE:
        print("❌ Selenium不可用")
        return
    
    try:
        # 创建注册器
        register = DirectBrowserRegister(log_fn=print)
        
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
        result_file = f"direct_browser_register_{timestamp}.json"
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print(f"💾 结果已保存: {result_file}")
        
    except Exception as e:
        print(f"❌ 注册异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")


if __name__ == "__main__":
    main()
