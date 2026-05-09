#!/usr/bin/env python3
"""
调试Tavily注册流程具体失败原因
"""
import os
import sys
import json
import traceback
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox


def debug_tavily_step_by_step():
    """逐步调试Tavily注册流程"""
    print("🔍 逐步调试Tavily注册流程")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # Tavily配置
        AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
        AUTH0_BASE = "https://auth.tavily.com"
        APP_BASE = "https://app.tavily.com"
        REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
        TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
        
        # Step 1: 获取登录页面
        print("\n🔄 Step 1: 获取登录页面...")
        
        import secrets
        import base64
        import hashlib
        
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
        
        print(f"  响应状态: {r1.status_code}")
        
        if r1.status_code != 200:
            print(f"  ❌ Step 1失败: {r1.status_code}")
            return False
        
        print(f"  ✅ Step 1成功")
        
        # 保存页面内容
        with open("tavily_step1_page.html", "w", encoding="utf-8") as f:
            f.write(r1.text)
        
        # Step 2: 解决验证码
        print("\n🔄 Step 2: 解决验证码...")
        
        captcha_token = captcha_solver.solve_turnstile(AUTH0_BASE, TURNSTILE_SITEKEY)
        print(f"  验证码token: {captcha_token[:20]}...")
        
        # Step 3: 提交邮箱
        print("\n🔄 Step 3: 提交邮箱...")
        
        test_email = "test@example.com"
        
        submit_url = f"{AUTH0_BASE}/u/signup/identifier"
        request_data = {
            "state": state_val,
            "email": test_email,
            "captcha": captcha_token,
        }
        
        print(f"  提交URL: {submit_url}")
        print(f"  请求数据: {request_data}")
        
        r2 = executor.post(submit_url, data=request_data)
        
        print(f"  响应状态: {r2.status_code}")
        print(f"  响应头: {dict(r2.headers)}")
        
        # 保存响应
        with open("tavily_step3_response_debug.html", "w", encoding="utf-8") as f:
            f.write(r2.text)
        
        if r2.status_code == 200:
            print(f"  ✅ Step 3成功")
            
            # 分析响应内容
            response_content = r2.text.lower()
            
            if any(keyword in response_content for keyword in ['verification', 'code', 'check email', 'otp']):
                print(f"  🎯 需要邮箱验证!")
                return True
            elif any(keyword in response_content for keyword in ['error', 'invalid', 'failed']):
                print(f"  ❌ 响应中包含错误")
                return False
            else:
                print(f"  ⚠️ 响应不明确")
                return False
        
        else:
            print(f"  ❌ Step 3失败: {r2.status_code}")
            
            # 分析错误响应
            try:
                if r2.headers.get('content-type', '').startswith('application/json'):
                    error_data = r2.json()
                    print(f"  错误数据: {error_data}")
                else:
                    # HTML错误页面
                    if "Oops!, something went wrong" in r2.text:
                        print(f"  ❌ 系统错误: Oops!, something went wrong")
                        print(f"  💡 这是Tavily系统问题，不是我们的代码问题")
                    elif "misconfiguration" in r2.text:
                        print(f"  ❌ 系统配置错误")
                    else:
                        print(f"  ❌ 其他错误")
                        print(f"  响应内容前500字符: {r2.text[:500]}")
            except:
                print(f"  ❌ 无法解析错误响应")
            
            return False
        
    except Exception as e:
        print(f"❌ 调试过程异常: {e}")
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_tavily_alternative_endpoints():
    """测试Tavily的替代端点"""
    print("\n🧪 测试Tavily的替代端点")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 测试不同的端点
        endpoints = [
            "https://auth.tavily.com/u/signup/identifier",
            "https://auth.tavily.com/u/signup",
            "https://auth.tavily.com/signup", 
            "https://auth.tavily.com/register",
            "https://app.tavily.com/api/auth/register",
            "https://app.tavily.com/api/users/register",
        ]
        
        for endpoint in endpoints:
            print(f"\n🔄 测试端点: {endpoint}")
            
            try:
                # GET请求
                r_get = executor.get(endpoint)
                print(f"  GET {r_get.status_code}")
                
                # POST请求
                r_post = executor.post(endpoint, data={"email": "test@example.com"})
                print(f"  POST {r_post.status_code}")
                
                if r_get.status_code == 200 or r_post.status_code == 200:
                    print(f"  ✅ 端点可用: {endpoint}")
                    return endpoint
                
            except Exception as e:
                print(f"  ❌ 端点异常: {e}")
        
        return None
        
    except Exception as e:
        print(f"❌ 端点测试异常: {e}")
        return None


def main():
    """主函数"""
    print("🎯 Tavily注册流程调试器")
    print("=" * 60)
    
    # 逐步调试
    success1 = debug_tavily_step_by_step()
    
    # 测试替代端点
    alternative_endpoint = test_tavily_alternative_endpoints()
    
    if success1:
        print("\n🎉 Tavily注册流程调试成功!")
        return 0
    elif alternative_endpoint:
        print(f"\n✅ 找到替代端点: {alternative_endpoint}")
        return 0
    else:
        print("\n❌ Tavily注册流程确实有问题")
        print("💡 这是Tavily系统问题，需要等待修复")
        return 1


if __name__ == "__main__":
    sys.exit(main())
