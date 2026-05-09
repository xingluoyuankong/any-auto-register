#!/usr/bin/env python3
"""
测试Cerebras不使用SDK Client header
或者使用不同的认证方式
"""
import json
import requests
import traceback


def test_without_sdk_client():
    """测试不使用x-sdk-client header"""
    print("🔧 测试不使用x-sdk-client header")
    print("=" * 60)
    
    test_email = "test@example.com"
    
    # 测试不同的header组合
    header_combinations = [
        # 组合1: 最小headers
        {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
        },
        # 组合2: 添加user-agent
        {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        },
        # 组合3: 添加origin
        {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
        },
        # 组合4: 使用Bearer而不是Basic
        {
            "content-type": "application/json",
            "authorization": "Bearer public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
        },
        # 组合5: 空的x-sdk-client
        {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "x-sdk-client": "",
        },
    ]
    
    for i, headers in enumerate(header_combinations):
        print(f"\n🔄 测试header组合 {i+1}: {list(headers.keys())}")
        
        try:
            data = {
                "email": test_email,
                "login_expiration_minutes": 30,
                "signup_expiration_minutes": 30,
            }
            
            r = requests.post(
                "https://web.stytch.com/sdk/v1/otps/email/login_or_create",
                headers=headers,
                data=json.dumps(data),
                timeout=10
            )
            
            print(f"  响应状态: {r.status_code}")
            
            if r.status_code == 200:
                print(f"  ✅ 组合 {i+1} 成功!")
                response_data = r.json()
                method_id = response_data.get("email_id", "")
                print(f"  method_id: {method_id}")
                return i+1, headers
            else:
                try:
                    error_data = r.json()
                    error_msg = error_data.get("error_message", "")
                    print(f"  ❌ 组合 {i+1} 失败: {error_msg}")
                except:
                    print(f"  ❌ 组合 {i+1} 失败: HTTP {r.status_code}")
        
        except Exception as e:
            print(f"  ❌ 组合 {i+1} 异常: {e}")
    
    return None, None


def test_different_endpoints():
    """测试不同的API端点"""
    print("\n🔧 测试不同的API端点")
    print("=" * 60)
    
    test_email = "test@example.com"
    
    endpoints = [
        "https://web.stytch.com/sdk/v1/otps/email/login_or_create",
        "https://web.stytch.com/v1/otps/email/login_or_create", 
        "https://web.stytch.com/sdk/v1/otps/email/send",
        "https://web.stytch.com/v1/otps/email/send",
    ]
    
    headers = {
        "content-type": "application/json",
        "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
    }
    
    data = {
        "email": test_email,
        "login_expiration_minutes": 30,
        "signup_expiration_minutes": 30,
    }
    
    for i, endpoint in enumerate(endpoints):
        print(f"\n🔄 测试端点 {i+1}: {endpoint}")
        
        try:
            r = requests.post(endpoint, headers=headers, data=json.dumps(data), timeout=10)
            
            print(f"  响应状态: {r.status_code}")
            
            if r.status_code == 200:
                print(f"  ✅ 端点 {i+1} 成功!")
                response_data = r.json()
                method_id = response_data.get("email_id", "")
                print(f"  method_id: {method_id}")
                return i+1, endpoint
            else:
                try:
                    error_data = r.json()
                    error_msg = error_data.get("error_message", "")
                    print(f"  ❌ 端点 {i+1} 失败: {error_msg}")
                except:
                    print(f"  ❌ 端点 {i+1} 失败: HTTP {r.status_code}")
        
        except Exception as e:
            print(f"  ❌ 端点 {i+1} 异常: {e}")
    
    return None, None


def test_cerebras_alternative_methods():
    """测试Cerebras的替代注册方法"""
    print("\n🔧 测试Cerebras的替代注册方法")
    print("=" * 60)
    
    # 方法1: 直接访问Cerebras注册页面
    print("🔄 方法1: 直接访问Cerebras注册页面")
    
    try:
        r = requests.get("https://cloud.cerebras.ai", timeout=10)
        print(f"  主页访问状态: {r.status_code}")
        
        if r.status_code == 200:
            # 查找注册相关的内容
            content = r.text.lower()
            
            signup_indicators = [
                "sign up",
                "register", 
                "create account",
                "get started",
                "join",
            ]
            
            found_indicators = [ind for ind in signup_indicators if ind in content]
            
            if found_indicators:
                print(f"  ✅ 发现注册指标: {found_indicators}")
                
                # 查找注册URL
                import re
                url_patterns = [
                    r'href=["\']([^"\']*signup[^"\']*)["\']',
                    r'href=["\']([^"\']*register[^"\']*)["\']',
                ]
                
                for pattern in url_patterns:
                    matches = re.findall(pattern, r.text, re.IGNORECASE)
                    if matches:
                        print(f"  📋 发现注册URL: {matches}")
                        
                        # 测试注册URL
                        for url in matches:
                            if url.startswith('/'):
                                full_url = f"https://cloud.cerebras.ai{url}"
                            else:
                                full_url = url
                            
                            try:
                                r2 = requests.get(full_url, timeout=10)
                                print(f"    {full_url}: {r2.status_code}")
                                
                                if r2.status_code == 200:
                                    print(f"    ✅ 注册页面可用: {full_url}")
                                    return full_url
                            except:
                                pass
            else:
                print(f"  ❌ 未发现注册指标")
        
    except Exception as e:
        print(f"  ❌ 访问主页失败: {e}")
    
    # 方法2: 测试API端点
    print("🔄 方法2: 测试API端点")
    
    api_endpoints = [
        "https://cloud.cerebras.ai/api/auth/register",
        "https://cloud.cerebras.ai/api/users/register",
        "https://cloud.cerebras.ai/api/v1/auth/register",
    ]
    
    for endpoint in api_endpoints:
        try:
            r = requests.get(endpoint, timeout=10)
            print(f"  {endpoint}: {r.status_code}")
            
            if r.status_code == 200:
                print(f"  ✅ API端点可用: {endpoint}")
                return endpoint
        except:
            pass
    
    return None


def main():
    """主函数"""
    print("🎯 Cerebras替代方法测试器")
    print("=" * 60)
    
    # 测试不使用SDK Client
    success_headers, working_headers = test_without_sdk_client()
    
    # 测试不同端点
    success_endpoint, working_endpoint = test_different_endpoints()
    
    # 测试替代方法
    alternative_url = test_cerebras_alternative_methods()
    
    if success_headers:
        print(f"\n✅ 找到可用的header组合: {success_headers}")
        print(f"✅ Headers: {working_headers}")
        
        # 生成修复代码
        print(f"\n🔧 修复后的代码:")
        print(f"```python")
        print(f"def step1_send_otp(self, email: str) -> str:")
        print(f'    """发送 OTP 到邮箱，返回 method_id。""')
        print(f"    self.log(f'发送验证码到 {email}...')")
        print(f"    r = self.ex.post(")
        print(f"        f'{STYTCH_ENV}/sdk/v1/otps/email/login_or_create',")
        print(f"        headers={working_headers},")
        print(f"        data=json.dumps({{" +
        print(f"            'email': email,")
        print(f"            'login_expiration_minutes': 30,")
        print(f"            'signup_expiration_minutes': 30,")
        print(f"        }),")
        print(f"    )")
        print(f"    # ... 其余代码")
        print(f"```")
        
        return 0
    elif success_endpoint:
        print(f"\n✅ 找到可用的端点: {success_endpoint}")
        print(f"✅ 端点: {working_endpoint}")
        return 0
    elif alternative_url:
        print(f"\n✅ 找到替代方法: {alternative_url}")
        return 0
    else:
        print(f"\n❌ 未找到可用的替代方法")
        print(f"💡 建议: Cerebras可能需要不同的注册方式")
        return 1


if __name__ == "__main__":
    exit(main())
