#!/usr/bin/env python3
"""
修复Cerebras SDK Client header生成
解决"The mobile header sent is invalid"错误
"""
import json
import base64
import uuid
import requests


def test_sdk_client_formats():
    """测试不同的SDK Client格式"""
    print("🔧 测试不同的SDK Client格式")
    print("=" * 60)
    
    # 测试不同的格式
    formats = [
        # 格式1: 当前格式
        {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
        },
        # 格式2: 简化格式
        {
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
        },
        # 格式3: 最小格式
        {
            "client_sdk_type": "javascript",
        },
        # 格式4: 添加更多字段
        {
            "event_id": str(uuid.uuid4()),
            "app_session_id": str(uuid.uuid4()),
            "persistent_id": str(uuid.uuid4()),
            "client_sdk_type": "javascript",
            "client_sdk_version": "6.0.9",
            "client_device": "web",
            "client_os": "unknown",
        },
        # 格式5: 使用不同的版本
        {
            "client_sdk_type": "javascript",
            "client_sdk_version": "5.0.0",
        },
    ]
    
    test_email = "test@example.com"
    
    for i, client_data in enumerate(formats):
        print(f"\n🔄 测试格式 {i+1}: {client_data}")
        
        try:
            # 生成header
            json_str = json.dumps(client_data, separators=(",", ":"))
            sdk_client = base64.b64encode(json_str.encode()).decode()
            
            print(f"  生成的header: {sdk_client[:50]}...")
            
            # 测试API
            headers = {
                "content-type": "application/json",
                "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
                "x-sdk-client": sdk_client,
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
                print(f"  ✅ 格式 {i+1} 成功!")
                response_data = r.json()
                method_id = response_data.get("email_id", "")
                print(f"  method_id: {method_id}")
                return i+1, client_data, sdk_client
            else:
                try:
                    error_data = r.json()
                    error_msg = error_data.get("error_message", "")
                    print(f"  ❌ 格式 {i+1} 失败: {error_msg}")
                except:
                    print(f"  ❌ 格式 {i+1} 失败: HTTP {r.status_code}")
        
        except Exception as e:
            print(f"  ❌ 格式 {i+1} 异常: {e}")
    
    return None, None, None


def test_real_cerebras_headers():
    """测试从真实Cerebras网站获取的headers"""
    print("\n🌐 测试从真实Cerebras网站获取的headers")
    print("=" * 60)
    
    try:
        # 访问Cerebras网站获取真实的headers
        r = requests.get("https://cloud.cerebras.ai", timeout=10)
        print(f"主页访问状态: {r.status_code}")
        
        if r.status_code == 200:
            # 查找页面中的SDK配置
            content = r.text
            
            # 查找Stytch相关配置
            import re
            
            # 查找可能的SDK client配置
            sdk_patterns = [
                r'x-sdk-client["\']?\s*:\s*["\']([^"\']+)["\']',
                r'sdkClient["\']?\s*:\s*["\']([^"\']+)["\']',
                r'stytch.*?client["\']?\s*:\s*["\']([^"\']+)["\']',
            ]
            
            for pattern in sdk_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    print(f"找到SDK配置: {matches}")
            
            # 查找可能的token
            token_patterns = [
                r'public-token[^"\']*["\']([^"\']+)["\']',
                r'token[^"\']*["\']([^"\']+)["\']',
            ]
            
            for pattern in token_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    print(f"找到token: {matches}")
        
    except Exception as e:
        print(f"访问Cerebras网站失败: {e}")


def main():
    """主函数"""
    print("🎯 Cerebras SDK Client修复器")
    print("=" * 60)
    
    # 测试不同格式
    success_format, client_data, sdk_client = test_sdk_client_formats()
    
    # 测试真实网站
    test_real_cerebras_headers()
    
    if success_format:
        print(f"\n✅ 找到可用格式: {success_format}")
        print(f"✅ 客户端数据: {client_data}")
        print(f"✅ SDK Client: {sdk_client}")
        
        # 生成修复后的代码
        print(f"\n🔧 修复后的代码:")
        print(f"```python")
        print(f"def _generate_sdk_client(self) -> str:")
        print(f'    """生成有效的 x-sdk-client header。""')
        print(f"    client_data = {json.dumps(client_data, indent=4)}")
        print(f"    json_str = json.dumps(client_data, separators=(\",\", \":\"))")
        print(f"    return base64.b64encode(json_str.encode()).decode()")
        print(f"```")
        
        return 0
    else:
        print(f"\n❌ 未找到可用的SDK Client格式")
        return 1


if __name__ == "__main__":
    exit(main())
