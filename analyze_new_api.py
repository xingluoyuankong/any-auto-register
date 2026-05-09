#!/usr/bin/env python3
"""
分析Grok新的API架构
从注册页面JavaScript中找到真实的API端点
"""
import re
import json
import time
import random
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def analyze_new_api():
    print("🔍 分析Grok新的API架构")
    print("=" * 60)
    
    # 创建会话
    session = cffi_requests.Session(impersonate="chrome133a", timeout=30)
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "sec-ch-ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"macOS"',
        "sec-fetch-dest": "document",
        "sec-fetch-mode": "navigate",
        "sec-fetch-site": "none",
        "sec-fetch-user": "?1",
        "upgrade-insecure-requests": "1"
    })
    
    # 1. 获取注册页面
    print("\n📄 获取注册页面...")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        print(f"  状态: {response.status_code}")
        print(f"  大小: {len(response.content)} bytes")
        
        if response.status_code != 200:
            print(f"  ❌ 无法获取注册页面")
            return False
            
    except Exception as e:
        print(f"  ❌ 获取页面失败: {e}")
        return False
    
    # 2. 分析JavaScript中的API端点
    print("\n🔍 分析JavaScript中的API端点...")
    content = response.text
    
    # 查找API相关的模式
    api_patterns = [
        r'/api/[^"\']*',
        r'/auth/[^"\']*',
        r'/v\d+/[^"\']*',
        r'/rpc/[^"\']*',
        r'/graphql[^"\']*',
        r'fetch\(["\']([^"\']+)["\']',
        r'post\(["\']([^"\']+)["\']',
        r'endpoint:\s*["\']([^"\']+)["\']',
        r'url:\s*["\']([^"\']+)["\']',
        r'path:\s*["\']([^"\']+)["\']',
        r'CreateEmailValidationCode',
        r'send.*code',
        r'verify.*code',
        r'validation.*code',
        r'email.*code'
    ]
    
    found_endpoints = set()
    found_functions = set()
    
    for pattern in api_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            if 'api' in match.lower() or 'auth' in match.lower() or 'rpc' in match.lower() or 'graphql' in match.lower():
                found_endpoints.add(match)
                print(f"  📍 发现端点: {match}")
            elif any(keyword in match.lower() for keyword in ['code', 'validation', 'email', 'send', 'verify']):
                found_functions.add(match)
                print(f"  🔧 发现函数: {match}")
    
    # 3. 查找Next.js API路由
    print("\n🔍 查找Next.js API路由...")
    nextjs_patterns = [
        r'/api/\w+',
        r'/_next/api/\w+',
        r'/api/auth/\w+',
        r'/api/v\d+/\w+'
    ]
    
    for pattern in nextjs_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            found_endpoints.add(match)
            print(f"  📍 Next.js端点: {match}")
    
    # 4. 查找表单action
    print("\n🔍 查找表单action...")
    form_patterns = [
        r'action=["\']([^"\']+)["\']',
        r'method=["\']([^"\']+)["\']',
        r'enctype=["\']([^"\']+)["\']'
    ]
    
    for pattern in form_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            print(f"  📋 表单属性: {pattern.split('[')[0].replace('r', '')}: {match}")
    
    # 5. 查找CSRF token或nonce
    print("\n🔍 查找安全token...")
    security_patterns = [
        r'nonce["\']?\s*:\s*["\']([^"\']+)["\']',
        r'csrf["\']?\s*:\s*["\']([^"\']+)["\']',
        r'token["\']?\s*:\s*["\']([^"\']+)["\']',
        r'x-nonce["\']?\s*:\s*["\']([^"\']+)["\']',
        r'x-csrf["\']?\s*:\s*["\']([^"\']+)["\']'
    ]
    
    for pattern in security_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            print(f"  🔐 安全token: {match}")
    
    # 6. 测试发现的端点
    print("\n🧪 测试发现的端点...")
    test_email = "test@example.com"
    
    # 常见的新端点
    potential_endpoints = [
        '/api/auth/send-verification-code',
        '/api/auth/create-email-validation',
        '/api/auth/request-code',
        '/api/v1/auth/send-code',
        '/api/auth/email/send-code',
        '/auth/send-code',
        '/api/email/send-verification',
        '/api/verification/send'
    ]
    
    # 添加发现的端点
    for endpoint in found_endpoints:
        if any(keyword in endpoint.lower() for keyword in ['auth', 'api', 'code', 'email', 'send']):
            potential_endpoints.append(endpoint)
    
    # 去重
    potential_endpoints = list(set(potential_endpoints))
    
    for endpoint in potential_endpoints[:10]:  # 限制测试数量
        print(f"\n  🎯 测试端点: {endpoint}")
        
        # 测试GET请求
        try:
            get_response = session.get(f'{ACCOUNTS_URL}{endpoint}', timeout=10)
            print(f"    GET {get_response.status_code} - {len(get_response.content)} bytes")
            
            if get_response.status_code == 200 and len(get_response.content) < 1000:
                # 可能是API响应
                try:
                    json_data = json.loads(get_response.content.decode('utf-8', errors='ignore'))
                    print(f"    📊 JSON响应: {json_data}")
                except:
                    content_preview = get_response.content[:200].decode('utf-8', errors='ignore')
                    print(f"    📄 内容预览: {content_preview}")
            
        except Exception as e:
            print(f"    ❌ GET异常: {e}")
        
        # 测试POST请求
        try:
            post_data = json.dumps({"email": test_email})
            post_response = session.post(f'{ACCOUNTS_URL}{endpoint}',
                headers={
                    'content-type': 'application/json',
                    'accept': 'application/json',
                    'origin': ACCOUNTS_URL,
                    'referer': f'{ACCOUNTS_URL}/sign-up'
                },
                data=post_data,
                timeout=10)
            
            print(f"    POST {post_response.status_code} - {len(post_response.content)} bytes")
            
            if post_response.status_code == 200:
                try:
                    json_data = json.loads(post_response.content.decode('utf-8', errors='ignore'))
                    print(f"    📊 JSON响应: {json_data}")
                    
                    # 检查是否是成功的OTP发送响应
                    if json_data.get('success') or json_data.get('status') == 'success' or json_data.get('message'):
                        print(f"    🎉 可能是有效的OTP发送端点!")
                        return endpoint
                        
                except:
                    content_preview = post_response.content[:200].decode('utf-8', errors='ignore')
                    print(f"    📄 内容预览: {content_preview}")
            
        except Exception as e:
            print(f"    ❌ POST异常: {e}")
        
        # 添加延迟
        time.sleep(random.uniform(0.5, 1.0))
    
    print(f"\n❌ 未找到有效的OTP发送端点")
    return None

def main():
    endpoint = analyze_new_api()
    
    print("\n" + "=" * 60)
    if endpoint:
        print(f"🎯 结论: 找到新的API端点: {endpoint}")
        print("✅ 需要更新代码使用新的端点")
    else:
        print("🎯 结论: 未找到有效的API端点")
        print("❌ 可能需要:")
        print("  - 分析浏览器网络请求")
        print("  - 检查是否有动态生成的端点")
        print("  - 确认是否需要特殊的认证流程")
    
    return endpoint is not None

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
