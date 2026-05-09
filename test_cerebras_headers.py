#!/usr/bin/env python3
"""测试 Cerebras 注册 - 尝试添加更多 headers"""
import json
import uuid
import base64
from curl_cffi import requests

STYTCH_PUBLIC_TOKEN = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
STYTCH_ENV = "https://web.stytch.com"

def generate_sdk_client():
    client_data = {
        "event_id": str(uuid.uuid4()),
        "app_session_id": str(uuid.uuid4()),
        "persistent_id": str(uuid.uuid4()),
        "client_sdk_type": "javascript",
        "client_sdk_version": "6.0.9",
    }
    return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

def test_with_headers(name, extra_headers, proxy=None):
    """测试特定 headers"""
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"{'='*60}")
    
    url = f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create"
    
    headers = {
        "content-type": "application/json",
        "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
        "x-sdk-client": generate_sdk_client(),
    }
    headers.update(extra_headers)
    
    print(f"Headers: {json.dumps(headers, indent=2)}")
    
    data = {
        "email": f"test_{uuid.uuid4().hex[:6]}@test.com",
        "login_expiration_minutes": 30,
        "signup_expiration_minutes": 30,
    }
    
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
        
        print(f"Status: {r.status_code}")
        try:
            resp = r.json()
            print(f"Response: {json.dumps(resp, indent=2)}")
            if r.status_code == 200:
                print("✅ 成功!")
                return True
        except:
            print(f"Response: {r.text}")
    except Exception as e:
        print(f"Error: {e}")
    
    return False

if __name__ == "__main__":
    proxy = "http://127.0.0.1:7897"
    
    # 测试不同的 header 组合
    variations = [
        ("基础", {}),
        ("Origin", {"origin": "https://cloud.cerebras.ai"}),
        ("Referer", {"referer": "https://cloud.cerebras.ai/"}),
        ("Origin+Referer", {
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
        }),
        ("完整", {
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
            "accept": "application/json",
            "accept-language": "en-US,en;q=0.9",
        }),
        ("X-Stytch-Client", {
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
            "x-stytch-client": "stytch-javascript/6.0.9",
        }),
    ]
    
    for name, headers in variations:
        if test_with_headers(name, headers, proxy):
            print(f"\n🎉 找到有效组合: {name}")
            break
    else:
        print("\n❌ 所有 header 组合都失败了")
