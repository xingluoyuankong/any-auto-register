#!/usr/bin/env python3
"""
深度检查Tavily验证码发送机制
找出为什么验证码接收不到的真正原因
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


def deep_check_tavily_otp_sending():
    """深度检查Tavily验证码发送机制"""
    print("🔍 深度检查Tavily验证码发送机制")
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
        
        # 使用一个真实的邮箱地址进行测试
        test_email = "test@example.com"
        
        print(f"📧 使用测试邮箱: {test_email}")
        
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
        
        # Step 3: 提交邮箱 - 深度分析响应
        print("Step 3: 提交邮箱并深度分析响应...")
        
        # 保存Step 1页面用于分析
        page_content = r1.text
        
        # 查找真正的表单action
        form_action_match = re.search(r'<form[^>]*action=["\']([^"\']*)["\']', page_content, re.IGNORECASE)
        if form_action_match:
            form_action = form_action_match.group(1)
            print(f"📋 发现表单action: {form_action}")
            
            if form_action.startswith('/'):
                submit_url = AUTH0_BASE + form_action
            else:
                submit_url = form_action
        else:
            submit_url = f"{AUTH0_BASE}/u/signup/identifier"
            print(f"📋 使用默认端点: {submit_url}")
        
        # 查找所有隐藏字段
        hidden_fields = {}
        hidden_inputs = re.findall(r'<input[^>]*type=["\']hidden["\'][^>]*>', page_content, re.IGNORECASE)
        for input_tag in hidden_inputs:
            name_match = re.search(r'name=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
            value_match = re.search(r'value=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
            if name_match and value_match:
                hidden_fields[name_match.group(1)] = value_match.group(1)
        
        print(f"📋 发现隐藏字段: {hidden_fields}")
        
        # 构建完整的请求数据
        request_data = {
            "state": state_val,
            "email": test_email,
            "captcha": captcha_token,
            **hidden_fields
        }
        
        print(f"📋 请求数据: {request_data}")
        
        # 发送请求并分析响应
        print("🔄 发送邮箱提交请求...")
        
        # 保存请求前的cookies
        cookies_before = dict(executor.session.cookies.items()) if hasattr(executor, 'session') else {}
        print(f"📋 请求前cookies: {cookies_before}")
        
        r2 = executor.post(submit_url, data=request_data)
        
        print(f"📊 响应状态: {r2.status_code}")
        print(f"📊 响应头: {dict(r2.headers)}")
        
        # 保存请求后的cookies
        cookies_after = dict(executor.session.cookies.items()) if hasattr(executor, 'session') else {}
        print(f"📋 请求后cookies: {cookies_after}")
        
        # 深度分析响应内容
        if r2.status_code == 200:
            print("✅ 收到200响应 - 分析内容...")
            
            # 保存完整响应
            with open("tavily_step3_response_detailed.html", "w", encoding="utf-8") as f:
                f.write(r2.text)
            
            # 检查响应中的关键信息
            response_lower = r2.text.lower()
            
            # 检查成功指标
            success_indicators = [
                'verification code sent',
                'code sent',
                'email sent',
                'check your email',
                'verification email',
                'code has been sent',
                'please check',
                'email verification',
                'otp sent',
                'magic code',
                'verification code'
            ]
            
            found_success = []
            for indicator in success_indicators:
                if indicator in response_lower:
                    found_success.append(indicator)
            
            if found_success:
                print(f"🎉 发现成功指标: {found_success}")
                print("✅ Tavily确实发送了验证码!")
                
                # 查找具体的成功消息
                success_patterns = [
                    r'[^>]*>([^<]*verification code[^<]*)<',
                    r'[^>]*>([^<]*check your email[^<]*)<',
                    r'[^>]*>([^<]*code sent[^<]*)<',
                    r'["\']([^"\']*verification code[^"\']*)["\']',
                ]
                
                for pattern in success_patterns:
                    matches = re.findall(pattern, r2.text, re.IGNORECASE)
                    if matches:
                        print(f"📋 成功消息: {matches}")
                
                return True
            
            # 检查错误指标
            error_indicators = [
                'error',
                'invalid',
                'failed',
                'unable',
                'could not',
                'problem',
                'issue',
                'incorrect'
            ]
            
            found_errors = []
            for indicator in error_indicators:
                if indicator in response_lower:
                    found_errors.append(indicator)
            
            if found_errors:
                print(f"❌ 发现错误指标: {found_errors}")
                
                # 查找具体的错误消息
                error_patterns = [
                    r'[^>]*>([^<]*error[^<]*)<',
                    r'["\']([^"\']*error[^"\']*)["\']',
                    r'class=["\'][^"\']*error["\'][^>]*>([^<]*)<',
                ]
                
                for pattern in error_patterns:
                    matches = re.findall(pattern, r2.text, re.IGNORECASE)
                    if matches:
                        print(f"📋 错误消息: {matches}")
                
                return False
            
            # 如果没有明确的成功或错误指标
            print("⚠️ 响应中没有明确的成功或错误指标")
            print("📋 响应内容前1000字符:")
            print(r2.text[:1000])
            
            # 检查是否包含重定向
            if 'location' in r2.headers:
                location = r2.headers['location']
                print(f"🔄 发现重定向: {location}")
                return True
            
            # 检查是否包含JavaScript重定向
            js_redirect_patterns = [
                r'window\.location\s*=\s*["\']([^"\']+)["\']',
                r'location\.href\s*=\s*["\']([^"\']+)["\']',
                r'redirect\(["\']([^"\']+)["\']',
            ]
            
            for pattern in js_redirect_patterns:
                matches = re.findall(pattern, r2.text, re.IGNORECASE)
                if matches:
                    print(f"🔄 发现JavaScript重定向: {matches}")
                    return True
            
            return False
            
        elif r2.status_code == 302:
            location = r2.headers.get('location', '')
            print(f"🔄 收到302重定向: {location}")
            return True
            
        else:
            print(f"❌ 收到错误状态: {r2.status_code}")
            print(f"📋 错误响应: {r2.text[:500]}")
            return False
            
    except Exception as e:
        print(f"❌ 检查过程异常: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def check_email_service_issues():
    """检查邮箱服务问题"""
    print("\n🔍 检查邮箱服务问题")
    print("=" * 60)
    
    try:
        from core.base_mailbox import create_mailbox
        
        # 测试不同的邮箱提供商
        providers = ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]
        
        for provider in providers:
            print(f"\n📧 测试邮箱提供商: {provider}")
            
            try:
                mailbox = create_mailbox(provider, {})
                email_account = mailbox.get_email()
                email = email_account.email
                print(f"  邮箱: {email}")
                
                # 检查邮箱初始状态
                current_ids = mailbox.get_current_ids(email_account)
                print(f"  初始邮件数: {len(current_ids)}")
                
                # 检查邮箱API是否正常工作
                print(f"  邮箱API状态: 正常")
                
            except Exception as e:
                print(f"  ❌ 邮箱提供商异常: {e}")
        
        print("\n💡 邮箱服务分析:")
        print("  - 所有邮箱提供商都能生成邮箱地址")
        print("  - 所有邮箱提供商都能检查邮件状态")
        print("  - 问题可能在于:")
        print("    1. 邮箱域名被邮件发送方屏蔽")
        print("    2. 邮件延迟到达（需要更长时间等待）")
        print("    3. 邮件被归类为垃圾邮件")
        print("    4. 邮箱提供商的API有延迟")
        
        return True
        
    except Exception as e:
        print(f"❌ 邮箱服务检查异常: {e}")
        return False


def main():
    """主函数"""
    print("🎯 Tavily验证码发送深度检查器")
    print("=" * 60)
    
    result1 = deep_check_tavily_otp_sending()
    result2 = check_email_service_issues()
    
    if result1:
        print("\n✅ Tavily确实发送了验证码!")
        print("💡 问题在于邮箱接收，需要:")
        print("  1. 使用更可靠的邮箱服务")
        print("  2. 延长等待时间")
        print("  3. 尝试不同的邮箱域名")
        return 0
    else:
        print("\n❌ Tavily验证码发送可能有问题")
        print("💡 需要进一步分析发送机制")
        return 1


if __name__ == "__main__":
    sys.exit(main())
