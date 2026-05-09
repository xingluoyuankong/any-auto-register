#!/usr/bin/env python3
"""
修复Cerebras Bundle ID问题
通过获取正确的app bundle ID
"""
import requests
import json
import re


def get_cerebras_bundle_id():
    """从Cerebras网站获取正确的bundle ID"""
    print("🔍 从Cerebras网站获取bundle ID")
    print("=" * 60)
    
    try:
        # 访问Cerebras主页
        r = requests.get("https://cloud.cerebras.ai", timeout=10)
        print(f"主页访问状态: {r.status_code}")
        
        if r.status_code == 200:
            content = r.text
            
            # 查找Stytch配置
            stytch_patterns = [
                r'public-token[^"\']*["\']([^"\']+)["\']',
                r'stytch[^"\']*["\']([^"\']+)["\']',
                r'bundle[^"\']*["\']([^"\']+)["\']',
                r'app[^"\']*["\']([^"\']+)["\']',
            ]
            
            found_configs = {}
            for pattern in stytch_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    found_configs[pattern] = matches
            
            print("找到的配置:")
            for pattern, matches in found_configs.items():
                print(f"  {pattern}: {matches}")
            
            # 查找JavaScript中的配置
            js_patterns = [
                r'window\.[^;]*stytch[^;]*',
                r'stytch\.[^;]*',
                r'bundleId[^;]*',
            ]
            
            for pattern in js_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    print(f"JS配置: {matches}")
            
            # 查找可能的bundle ID格式
            bundle_patterns = [
                r'com\.[a-zA-Z0-9\.]+',
                r'ai\.[a-zA-Z0-9\.]+',
                r'cerebras\.[a-zA-Z0-9\.]+',
            ]
            
            for pattern in bundle_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    print(f"可能的bundle ID: {matches}")
            
            return found_configs
        
    except Exception as e:
        print(f"访问失败: {e}")
        return None


def test_common_bundle_ids():
    """测试常见的bundle ID"""
    print("\n🧪 测试常见的bundle ID")
    print("=" * 60)
    
    common_bundle_ids = [
        "com.cerebras.cloud",
        "ai.cerebras.cloud", 
        "com.cerebras.app",
        "ai.cerebras.app",
        "cloud.cerebras.ai",
        "app.cerebras.ai",
        "web.cerebras.ai",
        "cerebras.cloud.web",
        "cerebras.ai.web",
    ]
    
    test_email = "test@example.com"
    
    for bundle_id in common_bundle_ids:
        print(f"\n🔄 测试bundle ID: {bundle_id}")
        
        try:
            # 生成SDK client
            client_data = {
                "event_id": "test-event",
                "app_session_id": "test-session", 
                "persistent_id": "test-persistent",
                "client_sdk_type": "javascript",
                "client_sdk_version": "6.0.9",
                "bundle_id": bundle_id,
            }
            
            json_str = json.dumps(client_data, separators=(",", ":"))
            sdk_client = __import__('base64').b64encode(json_str.encode()).decode()
            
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
                print(f"  ✅ 成功! bundle ID: {bundle_id}")
                return bundle_id
            else:
                try:
                    error_data = r.json()
                    error_msg = error_data.get("error_message", "")
                    print(f"  ❌ 失败: {error_msg}")
                except:
                    print(f"  ❌ 失败: HTTP {r.status_code}")
        
        except Exception as e:
            print(f"  ❌ 异常: {e}")
    
    return None


def test_without_bundle_id():
    """测试不使用bundle ID"""
    print("\n🧪 测试不使用bundle ID")
    print("=" * 60)
    
    try:
        test_email = "test@example.com"
        
        # 尝试最简单的headers
        headers = {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "origin": "https://cloud.cerebras.ai",
            "referer": "https://cloud.cerebras.ai/",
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
        
        print(f"响应状态: {r.status_code}")
        
        if r.status_code == 200:
            print("✅ 成功! 不需要bundle ID")
            return True
        else:
            try:
                error_data = r.json()
                error_msg = error_data.get("error_message", "")
                print(f"❌ 失败: {error_msg}")
            except:
                print(f"❌ 失败: HTTP {r.status_code}")
    
    except Exception as e:
        print(f"❌ 异常: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 Cerebras Bundle ID修复器")
    print("=" * 60)
    
    # 获取网站配置
    configs = get_cerebras_bundle_id()
    
    # 测试常见bundle ID
    working_bundle_id = test_common_bundle_ids()
    
    # 测试不使用bundle ID
    success_without_bundle = test_without_bundle_id()
    
    if working_bundle_id:
        print(f"\n✅ 找到可用的bundle ID: {working_bundle_id}")
        
        # 生成修复代码
        print(f"\n🔧 修复代码:")
        print(f"```python")
        print(f"def _generate_sdk_client(self) -> str:")
        print(f'    """生成有效的 x-sdk-client header。""')
        print(f"    client_data = {{")
        print(f"        'event_id': str(uuid.uuid4()),")
        print(f"        'app_session_id': str(uuid.uuid4()),")
        print(f"        'persistent_id': str(uuid.uuid4()),")
        print(f"        'client_sdk_type': 'javascript',")
        print(f"        'client_sdk_version': '6.0.9',")
        print(f"        'bundle_id': '{working_bundle_id}',")
        print(f"    }}")
        print(f"    json_str = json.dumps(client_data, separators=(',', ':'))")
        print(f"    return base64.b64encode(json_str.encode()).decode()")
        print(f"```")
        
        return 0
    elif success_without_bundle:
        print(f"\n✅ 不需要bundle ID也能工作")
        return 0
    else:
        print(f"\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    exit(main())
