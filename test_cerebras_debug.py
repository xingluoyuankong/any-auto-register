#!/usr/bin/env python3
"""Cerebras 注册调试脚本 - 实时监控请求响应"""
import json
import uuid
import base64
from curl_cffi import requests

CLOUD_BASE = "https://cloud.cerebras.ai"
STYTCH_PUBLIC_TOKEN = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
STYTCH_ENV = "https://web.stytch.com"

def generate_sdk_client() -> str:
    """生成有效的 x-sdk-client header。"""
    client_data = {
        "event_id": str(uuid.uuid4()),
        "app_session_id": str(uuid.uuid4()),
        "persistent_id": str(uuid.uuid4()),
        "client_sdk_type": "javascript",
        "client_sdk_version": "6.0.9",
    }
    json_str = json.dumps(client_data, separators=(",", ":"))
    return base64.b64encode(json_str.encode()).decode()

def test_send_otp(email: str, proxy: str = None):
    """测试发送 OTP，打印详细请求响应"""
    print(f"\n{'='*60}")
    print(f"测试发送 OTP 到: {email}")
    print(f"代理: {proxy}")
    print(f"{'='*60}")
    
    # 准备请求
    url = f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create"
    sdk_client = generate_sdk_client()
    
    headers = {
        "content-type": "application/json",
        "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
        "x-sdk-client": sdk_client,
    }
    
    data = {
        "email": email,
        "login_expiration_minutes": 30,
        "signup_expiration_minutes": 30,
    }
    
    print(f"\n[请求详情]")
    print(f"URL: {url}")
    print(f"Headers: {json.dumps(headers, indent=2)}")
    print(f"Body: {json.dumps(data, indent=2)}")
    
    # 解码 x-sdk-client
    decoded = base64.b64decode(sdk_client).decode()
    print(f"\n[x-sdk-client 解码]: {decoded}")
    
    # 发送请求
    try:
        proxies = {"http": proxy, "https": proxy} if proxy else None
        r = requests.post(
            url,
            headers=headers,
            json=data,
            proxies=proxies,
            timeout=30,
            impersonate="chrome124"
        )
        
        print(f"\n[响应详情]")
        print(f"Status: {r.status_code}")
        print(f"Headers: {dict(r.headers)}")
        
        try:
            resp_data = r.json()
            print(f"Body: {json.dumps(resp_data, indent=2)}")
        except:
            print(f"Body: {r.text}")
            
        if r.status_code != 200:
            error = resp_data.get("error_message", "") if 'resp_data' in dir() else ""
            print(f"\n❌ 错误: {error}")
            return None
            
        method_id = resp_data.get("email_id", "")
        print(f"\n✅ 成功! method_id={method_id}")
        return method_id
        
    except Exception as e:
        print(f"\n❌ 请求异常: {e}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    import sys
    
    # 使用命令行参数或默认值
    test_email = sys.argv[1] if len(sys.argv) > 1 else f"test{uuid.uuid4().hex[:8]}@test.com"
    test_proxy = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:7897"
    
    test_send_otp(test_email, test_proxy)
