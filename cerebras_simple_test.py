#!/usr/bin/env python3
"""
简化的Cerebras测试
专注于找到解决方案
"""
import json
import requests


def test_cerebras_simple():
    """简化的Cerebras测试"""
    print("🔧 简化的Cerebras测试")
    print("=" * 60)
    
    test_email = "test@example.com"
    
    # 测试1: 不使用x-sdk-client
    print("🔄 测试1: 不使用x-sdk-client")
    try:
        headers = {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
        }
        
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
            print("  ✅ 成功! 不需要x-sdk-client")
            return True
        else:
            print(f"  ❌ 失败: {r.text}")
    
    except Exception as e:
        print(f"  ❌ 异常: {e}")
    
    # 测试2: 使用空的x-sdk-client
    print("\n🔄 测试2: 使用空的x-sdk-client")
    try:
        headers = {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "x-sdk-client": "",
        }
        
        r = requests.post(
            "https://web.stytch.com/sdk/v1/otps/email/login_or_create",
            headers=headers,
            data=json.dumps(data),
            timeout=10
        )
        
        print(f"  响应状态: {r.status_code}")
        if r.status_code == 200:
            print("  ✅ 成功! 空的x-sdk-client")
            return True
        else:
            print(f"  ❌ 失败: {r.text}")
    
    except Exception as e:
        print(f"  ❌ 异常: {e}")
    
    # 测试3: 使用不同的端点
    print("\n🔄 测试3: 使用不同的端点")
    try:
        headers = {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
        }
        
        r = requests.post(
            "https://web.stytch.com/v1/otps/email/login_or_create",
            headers=headers,
            data=json.dumps(data),
            timeout=10
        )
        
        print(f"  响应状态: {r.status_code}")
        if r.status_code == 200:
            print("  ✅ 成功! 使用/v1/端点")
            return True
        else:
            print(f"  ❌ 失败: {r.text}")
    
    except Exception as e:
        print(f"  ❌ 异常: {e}")
    
    # 测试4: 访问Cerebras主页
    print("\n🔄 测试4: 访问Cerebras主页")
    try:
        r = requests.get("https://cloud.cerebras.ai", timeout=10)
        print(f"  主页状态: {r.status_code}")
        
        if r.status_code == 200:
            content = r.text.lower()
            if "sign up" in content or "register" in content:
                print("  ✅ 主页有注册功能")
                return True
            else:
                print("  ❌ 主页没有注册功能")
        
    except Exception as e:
        print(f"  ❌ 异常: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 Cerebras简化测试器")
    print("=" * 60)
    
    success = test_cerebras_simple()
    
    if success:
        print("\n✅ 找到解决方案!")
        return 0
    else:
        print("\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    exit(main())
