#!/usr/bin/env python3
"""
深度分析Tavily Step 3响应
检查是否真正发送验证码，找出根本问题
"""
import os
import sys
import json
import re
import secrets
import base64
import hashlib
import urllib.parse
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver


def deep_analyze_tavily_step3():
    """深度分析Tavily Step 3响应"""
    print("🔍 深度分析Tavily Step 3响应")
    print("=" * 60)
    
    # Tavily配置
    AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
    AUTH0_BASE = "https://auth.tavily.com"
    APP_BASE = "https://app.tavily.com"
    REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
    TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
    
    try:
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # Step 1: 获取登录页面
        print("Step 1: 获取登录页面...")
        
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
        
        r1 = executor.get(f"{AUTH0_BASE}/authorize", params=params)
        
        if r1.status_code != 200:
            print(f"❌ Step 1失败: {r1.status_code}")
            return False
        
        print("✅ Step 1成功")
        
        # Step 2: 解决验证码
        print("Step 2: 解决验证码...")
        captcha_token = captcha_solver.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        print("✅ Step 2成功")
        
        # Step 3: 提交邮箱 - 深度分析
        print("Step 3: 深度分析邮箱提交...")
        
        email = "test@example.com"
        
        # 保存Step 1的页面内容用于分析
        page_content = r1.text
        
        # 查找所有可能的表单action
        form_actions = re.findall(r'action=["\']([^"\']+)["\']', page_content, re.IGNORECASE)
        print(f"📋 找到表单action: {form_actions}")
        
        # 查找所有可能的API端点
        api_patterns = [
            r'["\']([^"\']*otps[^"\']*)["\']',
            r'["\']([^"\']*signup[^"\']*)["\']',
            r'["\']([^"\']*email[^"\']*)["\']',
            r'["\']([^"\']*identifier[^"\']*)["\']',
        ]
        
        possible_endpoints = []
        for pattern in api_patterns:
            matches = re.findall(pattern, page_content, re.IGNORECASE)
            possible_endpoints.extend(matches)
        
        print(f"📋 可能的API端点: {list(set(possible_endpoints))}")
        
        # 查找JavaScript中的AJAX调用
        ajax_patterns = [
            r'fetch\(["\']([^"\']+)["\']',
            r'ajax\(["\']([^"\']+)["\']',
            r'\.post\(["\']([^"\']+)["\']',
            r'\.get\(["\']([^"\']+)["\']',
        ]
        
        ajax_endpoints = []
        for pattern in ajax_patterns:
            matches = re.findall(pattern, page_content, re.IGNORECASE)
            ajax_endpoints.extend(matches)
        
        print(f"📋 AJAX端点: {list(set(ajax_endpoints))}")
        
        # 尝试多个可能的端点
        endpoints_to_try = [
            f"{AUTH0_BASE}/u/signup/identifier",  # 原始端点
            f"{AUTH0_BASE}/usernamepassword/login",  # 备用端点
            f"{AUTH0_BASE}/u/email-identifier/send",  # 邮件发送端点
            f"{AUTH0_BASE}/u/email/send",  # 简化邮件端点
        ]
        
        # 添加从页面中找到的端点
        for endpoint in possible_endpoints + ajax_endpoints:
            if endpoint.startswith('/'):
                full_endpoint = AUTH0_BASE + endpoint
                if full_endpoint not in endpoints_to_try:
                    endpoints_to_try.append(full_endpoint)
        
        print(f"\n🔄 测试 {len(endpoints_to_try)} 个端点...")
        
        for i, endpoint in enumerate(endpoints_to_try):
            print(f"\n--- 测试端点 {i+1}/{len(endpoints_to_try)}: {endpoint} ---")
            
            try:
                data = {
                    "state": state_val,
                    "email": email,
                    "captcha": captcha_token,
                }
                
                # 尝试不同的请求方式
                test_cases = [
                    ("POST", data),
                    ("POST", json.dumps(data)),
                    ("GET", None),
                ]
                
                for method, payload in test_cases:
                    try:
                        print(f"  尝试 {method} 请求...")
                        
                        if method == "POST":
                            if isinstance(payload, dict):
                                r = executor.post(endpoint, data=payload)
                            else:
                                r = executor.post(endpoint, data=payload, headers={"content-type": "application/json"})
                        else:
                            r = executor.get(endpoint, params=data)
                        
                        print(f"  响应状态: {r.status_code}")
                        print(f"  响应头: {dict(r.headers)}")
                        
                        # 分析响应内容
                        if r.status_code == 200:
                            print("  ✅ 200响应 - 分析内容...")
                            
                            # 检查是否包含成功指标
                            success_indicators = [
                                'success', 'sent', 'verification', 'code', 'email',
                                'otp', 'check', 'inbox', 'message'
                            ]
                            
                            content_lower = r.text.lower()
                            found_indicators = []
                            for indicator in success_indicators:
                                if indicator in content_lower:
                                    found_indicators.append(indicator)
                            
                            print(f"  成功指标: {found_indicators}")
                            
                            # 检查是否包含错误
                            error_indicators = [
                                'error', 'invalid', 'failed', 'missing', 'required'
                            ]
                            
                            found_errors = []
                            for indicator in error_indicators:
                                if indicator in content_lower:
                                    found_errors.append(indicator)
                            
                            print(f"  错误指标: {found_errors}")
                            
                            # 保存完整响应用于进一步分析
                            with open(f"tavily_step3_response_{i+1}_{method}.html", "w", encoding="utf-8") as f:
                                f.write(r.text)
                            
                            print(f"  响应内容前500字符:")
                            print(r.text[:500])
                            
                            # 如果看起来成功，返回这个端点
                            if len(found_indicators) > len(found_errors):
                                print(f"  🎯 这个端点看起来成功!")
                                return {
                                    'success': True,
                                    'endpoint': endpoint,
                                    'method': method,
                                    'response': r.text,
                                    'indicators': found_indicators
                                }
                        
                        elif r.status_code == 302:
                            location = r.headers.get('location', '')
                            print(f"  🔄 重定向到: {location}")
                            return {
                                'success': True,
                                'endpoint': endpoint,
                                'method': method,
                                'redirect': location
                            }
                        
                        else:
                            print(f"  ❌ 失败响应: {r.text[:200]}...")
                            
                    except Exception as e:
                        print(f"  ❌ {method} 请求异常: {e}")
                        continue
                        
            except Exception as e:
                print(f"❌ 端点 {endpoint} 测试异常: {e}")
                continue
        
        print("\n❌ 所有端点都失败了")
        return False
        
    except Exception as e:
        print(f"❌ 分析过程异常: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def main():
    """主函数"""
    print("🎯 Tavily Step 3深度分析器")
    print("=" * 60)
    
    result = deep_analyze_tavily_step3()
    
    if result:
        print("\n✅ 找到了可能成功的端点!")
        print(f"端点: {result['endpoint']}")
        print(f"方法: {result['method']}")
        return 0
    else:
        print("\n❌ 未找到成功的端点")
        return 1


if __name__ == "__main__":
    sys.exit(main())
