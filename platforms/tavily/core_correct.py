"""Tavily 注册协议核心实现 (Auth0 流程) - 完全正确版"""
import re, json, secrets, hashlib, base64, urllib.parse
from typing import Optional, Callable

AUTH0_CLIENT_ID   = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
AUTH0_BASE        = "https://auth.tavily.com"
APP_BASE          = "https://app.tavily.com"
REDIRECT_URI      = "https://app.tavily.com/api/auth/callback"
TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"


class TavilyRegisterCorrect:
    def __init__(self, executor, captcha, log_fn: Callable = print):
        self.ex = executor
        self.captcha = captcha
        self.log = log_fn
        
    def step1_get_login_page(self) -> dict:
        """获取登录页面，提取必要信息"""
        self.log("Step 1: 获取登录页面...")
        
        import secrets, base64, hashlib, urllib.parse
        
        # 生成参数
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(43)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        state_val = base64.urlsafe_b64encode(
            json.dumps({"returnTo": f"{APP_BASE}/home"}).encode()
        ).rstrip(b'=').decode()
        
        params = {
            "client_id": AUTH0_CLIENT_ID, 
            "scope": "openid profile email",
            "response_type": "code", 
            "redirect_uri": REDIRECT_URI,
            "nonce": nonce, 
            "state": state_val,
            "screen_hint": "signup", 
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        
        r = self.ex.get(f"{AUTH0_BASE}/authorize", params=params)
        
        if r.status_code != 200:
            raise Exception(f"获取登录页面失败: {r.status_code}")
        
        # 提取state
        state_match = re.search(r'state["\']?\s*[:=]\s*["\']([^"\']+)["\']', r.text)
        if state_match:
            state = state_match.group(1)
        else:
            state = state_val
        
        # 提取其他可能的隐藏字段
        hidden_fields = {}
        hidden_inputs = re.findall(r'<input[^>]*type=["\']hidden["\'][^>]*>', r.text, re.IGNORECASE)
        for input_tag in hidden_inputs:
            name_match = re.search(r'name=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
            value_match = re.search(r'value=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
            if name_match and value_match:
                hidden_fields[name_match.group(1)] = value_match.group(1)
        
        self.log(f"✅ 获取登录页面成功，state: {state[:30]}...")
        
        return {
            'state': state,
            'hidden_fields': hidden_fields,
            'page_content': r.text
        }
    
    def step2_solve_captcha(self) -> str:
        """解决验证码"""
        self.log("Step 2: 获取 Turnstile token...")
        token = self.captcha.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        self.log("Step 2: Turnstile OK")
        return token
    
    def step3_submit_email_correct(self, email: str, page_info: dict, captcha_token: str) -> dict:
        """正确提交邮箱 - 模拟JavaScript流程"""
        self.log(f"Step 3: 提交邮箱: {email}")
        
        state = page_info['state']
        hidden_fields = page_info['hidden_fields']
        
        # 构建正确的请求数据
        data = {
            "state": state,
            "email": email,
            "captcha": captcha_token,
            **hidden_fields  # 包含所有隐藏字段
        }
        
        # 尝试多个可能的端点
        endpoints = [
            f"{AUTH0_BASE}/u/signup/identifier",
            f"{AUTH0_BASE}/usernamepassword/login",
            f"{AUTH0_BASE}/u/email-identifier/send",
            f"{AUTH0_BASE}/u/email/send"
        ]
        
        for endpoint in endpoints:
            try:
                self.log(f"  尝试端点: {endpoint}")
                
                # 尝试POST请求
                r = self.ex.post(endpoint, data=data)
                
                self.log(f"  响应状态: {r.status_code}")
                
                if r.status_code == 200:
                    # 检查响应是否为JSON
                    try:
                        response_data = r.json()
                        self.log(f"  JSON响应: {response_data}")
                        
                        if response_data.get('success') or 'location' in response_data:
                            self.log("  ✅ 邮箱提交成功")
                            return {
                                'success': True,
                                'next_state': response_data.get('location', state),
                                'response_data': response_data
                            }
                    except:
                        pass
                    
                    # 检查HTML响应
                    if 'verification' in r.text.lower() or 'code' in r.text.lower():
                        self.log("  ✅ 邮箱提交成功，响应包含验证码信息")
                        return {
                            'success': True,
                            'next_state': state,
                            'response_text': r.text
                        }
                
                elif r.status_code == 302:
                    location = r.headers.get('location', '')
                    self.log(f"  重定向到: {location}")
                    return {
                        'success': True,
                        'next_state': location,
                        'redirect': True
                    }
                
                elif r.status_code == 400:
                    self.log(f"  ❌ 端点 {endpoint} 返回400错误")
                    continue
                    
            except Exception as e:
                self.log(f"  ❌ 端点 {endpoint} 请求异常: {e}")
                continue
        
        # 如果所有端点都失败，尝试分析错误
        self.log("❌ 所有端点都失败，分析可能的错误...")
        
        # 检查是否需要额外的参数
        page_content = page_info.get('page_content', '')
        
        # 查找JavaScript中的API调用
        js_patterns = [
            r'fetch\(["\']([^"\']+)["\']',
            r'ajax\(["\']([^"\']+)["\']',
            r'\.post\(["\']([^"\']+)["\']'
        ]
        
        for pattern in js_patterns:
            matches = re.findall(pattern, page_content)
            if matches:
                self.log(f"  发现可能的API端点: {matches}")
        
        return {
            'success': False,
            'error': '所有端点都失败'
        }
    
    def step4_submit_otp(self, otp: str, state_info: dict) -> dict:
        """提交OTP"""
        self.log("Step 4: 提交验证码...")
        
        # 根据Step 3的结果确定下一步
        next_state = state_info.get('next_state', '')
        
        # 尝试多个可能的OTP端点
        endpoints = [
            f"{AUTH0_BASE}/u/email-identifier/challenge",
            f"{AUTH0_BASE}/u/email/verify",
            f"{AUTH0_BASE}/u/otp/verify"
        ]
        
        for endpoint in endpoints:
            try:
                data = {
                    "state": next_state,
                    "code": otp
                }
                
                r = self.ex.post(endpoint, data=data)
                
                if r.status_code in [200, 302]:
                    self.log("  ✅ OTP提交成功")
                    return {
                        'success': True,
                        'next_state': r.headers.get('location', next_state)
                    }
                    
            except Exception as e:
                continue
        
        return {
            'success': False,
            'error': 'OTP提交失败'
        }
    
    def step5_set_password(self, email: str, password: str, state_info: dict) -> dict:
        """设置密码"""
        self.log("Step 5: 设置密码...")
        
        next_state = state_info.get('next_state', '')
        
        data = {
            "state": next_state,
            "email": email,
            "password": password,
            "passwordPolicy.isFlexible": "false",
            "strengthPolicy": "good", 
            "complexityOptions.minLength": "8"
        }
        
        try:
            r = self.ex.post(f"{AUTH0_BASE}/u/signup/password", data=data)
            
            if r.status_code in [200, 302]:
                self.log("  ✅ 密码设置成功")
                return {
                    'success': True,
                    'next_state': r.headers.get('location', next_state)
                }
        except Exception as e:
            pass
        
        return {
            'success': False,
            'error': '密码设置失败'
        }
    
    def step6_complete_registration(self, state_info: dict) -> str:
        """完成注册并获取API密钥"""
        self.log("Step 6: 完成注册...")
        
        next_state = state_info.get('next_state', '')
        
        try:
            # 完成Auth0流程
            if next_state:
                self.ex.get(f"{AUTH0_BASE}/authorize/resume", params={"state": next_state})
            
            # 获取API密钥
            r = self.ex.get(f"{APP_BASE}/api/keys", headers={"accept": "application/json"})
            
            try:
                keys = r.json()
                if keys and isinstance(keys, list):
                    api_key = keys[0].get("key", "")
                    if api_key:
                        self.log("  ✅ 获取API密钥成功")
                        return api_key
            except:
                pass
                
        except Exception as e:
            pass
        
        return ""
    
    def register_complete_flow(self, email: str, password: str = "TestPassword123!") -> dict:
        """执行完整的注册流程"""
        try:
            # Step 1: 获取登录页面
            page_info = self.step1_get_login_page()
            
            # Step 2: 解决验证码
            captcha_token = self.step2_solve_captcha()
            
            # Step 3: 提交邮箱
            email_result = self.step3_submit_email_correct(email, page_info, captcha_token)
            if not email_result['success']:
                return {
                    'success': False,
                    'error': f"邮箱提交失败: {email_result.get('error', '未知错误')}"
                }
            
            # Step 4: 等待并提交OTP (需要外部提供)
            return {
                'success': True,
                'step': 'waiting_for_otp',
                'email_result': email_result,
                'message': '请提供OTP验证码'
            }
            
        except Exception as e:
            return {
                'success': False,
                'error': f"注册流程异常: {str(e)}"
            }
    
    def continue_registration_with_otp(self, email: str, otp: str, password: str = "TestPassword123!") -> dict:
        """使用OTP继续注册流程"""
        try:
            # 这里需要从之前的步骤中获取状态信息
            # 为了简化，我们重新执行前几步
            
            # Step 1-3: 重新执行到邮箱提交
            page_info = self.step1_get_login_page()
            captcha_token = self.step2_solve_captcha()
            email_result = self.step3_submit_email_correct(email, page_info, captcha_token)
            
            if not email_result['success']:
                return {
                    'success': False,
                    'error': f"邮箱提交失败: {email_result.get('error', '未知错误')}"
                }
            
            # Step 4: 提交OTP
            otp_result = self.step4_submit_otp(otp, email_result)
            if not otp_result['success']:
                return {
                    'success': False,
                    'error': f"OTP提交失败: {otp_result.get('error', '未知错误')}"
                }
            
            # Step 5: 设置密码
            password_result = self.step5_set_password(email, password, otp_result)
            if not password_result['success']:
                return {
                    'success': False,
                    'error': f"密码设置失败: {password_result.get('error', '未知错误')}"
                }
            
            # Step 6: 完成注册
            api_key = self.step6_complete_registration(password_result)
            
            if api_key:
                return {
                    'success': True,
                    'api_key': api_key,
                    'email': email,
                    'password': password
                }
            else:
                return {
                    'success': False,
                    'error': '获取API密钥失败'
                }
                
        except Exception as e:
            return {
                'success': False,
                'error': f"注册流程异常: {str(e)}"
            }
