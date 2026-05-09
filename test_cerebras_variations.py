#!/usr/bin/env python3
"""测试 Cerebras 注册 - 尝试多种 header 变体"""
import json
import uuid
import base64
from curl_cffi import requests

CLOUD_BASE = "https://cloud.cerebras.ai"
STYTCH_PUBLIC_TOKEN = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
STYTCH_ENV = "https://web.stytch.com"

def generate_sdk_client_v1():
    """原始格式 - javascript SDK"""
    client_data = {
        "event_id": str(uuid.uuid4()),
        "app_session_id": str(uuid.uuid4()),
        "persistent_id": str(uuid.uuid4()),
        "client_sdk_type": "javascript",
        "client_sdk_version": "6.0.9",
    }
    return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

def generate_sdk_client_v2():
    """尝试 web SDK"""
    client_data = {
        "event_id": str(uuid.uuid4()),
        "app_session_id": str(uuid.uuid4()),
        "persistent_id": str(uuid.uuid4()),
        "client_sdk_type": "web",
        "client_sdk_version": "6.0.9",
    }
    return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

def generate_sdk_client_v3():
    """尝试仅包含 version"""
    client_data = {
        "client_sdk_type": "javascript",
        "client_sdk_version": "6.0.9",
    }
    return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

def generate_sdk_client_v4():
    """尝试 React SDK 格式"""
    client_data = {
        "event_id": str(uuid.uuid4()),
        "app_session_id": str(uuid.uuid4()),
        "persistent_id": str(uuid.uuid4()),
        "client_sdk_type": "react",
        "client_sdk_version": "6.0.9",
    }
    return base64.b64encode(json.dumps(client_data, separators=(",", ":")).encode()).decode()

def test_with_variation(name, sdk_client_fn, proxy=None):
    """测试特定变体"""
    print(f"\n{'='*60}")
    print(f"测试变体: {name}")
    print(f"{'='*60}")
    
    url = f"{STYTCH_ENV}/sdk/v1/otps/email/login_or_create"
    sdk_client = sdk_client_fn()
    
    headers = {
        "content-type": "application/json",
        "authorization": f"Basic {STYTCH_PUBLIC_TOKEN}",
        "x-sdk-client": sdk_client,
    }
    
    # 解码显示
    decoded = base64.b64decode(sdk_client).decode()
    print(f"x-sdk-client: {decoded}")
    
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
    
    variations = [
        ("V1: javascript SDK", generate_sdk_client_v1),
        ("V2: web SDK", generate_sdk_client_v2),
        ("V3: minimal", generate_sdk_client_v3),
        ("V4: react SDK", generate_sdk_client_v4),
    ]
    
    for name, fn in variations:
        if test_with_variation(name, fn, proxy):
            print(f"\n🎉 找到有效变体: {name}")
            break
    else:
        print("\n❌ 所有变体都失败了")
