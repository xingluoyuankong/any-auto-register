#!/usr/bin/env python3
"""
深度分析OTP发送问题
彻底确认是否真的发送了邮件，还是只是返回了静态页面
"""
import re
import json
import time
import random
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def deep_analyze_otp():
    print("🔍 深度分析OTP发送问题")
    print("=" * 60)
    print("目标：确认是否真的发送了邮件，还是返回静态页面")
    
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
    
    # 1. 获取注册页面作为基准
    print("\n📄 步骤1: 获取注册页面作为基准")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        base_content = response.content.decode('utf-8', errors='ignore')
        print(f"  基准页面大小: {len(base_content)} bytes")
        print(f"  基准页面包含成功关键词: {any(kw in base_content.lower() for kw in ['email sent', 'check your email'])}")
    except Exception as e:
        print(f"  ❌ 获取基准页面失败: {e}")
        return False
    
    # 2. 测试API端点响应
    print("\n🎯 步骤2: 深度分析API端点响应")
    
    test_email = "test@example.com"
    api_endpoint = "/api/auth/send-verification-code"
    
    # 测试多种请求方式
    test_methods = [
        {
            "name": "标准JSON请求",
            "headers": {
                "content-type": "application/json",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up",
                "x-requested-with": "XMLHttpRequest"
            },
            "data": json.dumps({"email": test_email})
        },
        {
            "name": "无AJAX头请求",
            "headers": {
                "content-type": "application/json",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": json.dumps({"email": test_email})
        },
        {
            "name": "表单格式请求",
            "headers": {
                "content-type": "application/x-www-form-urlencoded",
                "accept": "application/json",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": f"email={test_email}"
        },
        {
            "name": "纯文本请求",
            "headers": {
                "content-type": "text/plain",
                "accept": "*/*",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            "data": test_email
        }
    ]
    
    for method in test_methods:
        print(f"\n  🔧 测试: {method['name']}")
        
        try:
            response = session.post(
                f"{ACCOUNTS_URL}{api_endpoint}",
                headers=method['headers'],
                data=method['data'],
                timeout=30
            )
            
            print(f"    HTTP状态: {response.status_code}")
            print(f"    响应大小: {len(response.content)} bytes")
            
            # 深度分析响应
            content = response.content.decode('utf-8', errors='ignore')
            
            # 检查是否与基准页面相同
            if content == base_content:
                print(f"    ❌ 响应与基准页面完全相同 - 可能是静态页面")
                continue
            
            # 检查相似度
            similarity = len(set(content) & set(base_content)) / len(set(content) | set(base_content))
            print(f"    📊 与基准页面相似度: {similarity:.2%}")
            
            if similarity > 0.9:
                print(f"    ❌ 响应与基准页面高度相似 - 可能是静态页面")
                continue
            
            # 检查是否是真正的API响应
            if response.status_code == 200:
                # 尝试解析JSON
                try:
                    json_response = response.json()
                    print(f"    📊 JSON响应: {json_response}")
                    
                    # 检查是否有动态内容
                    if any(key in str(json_response).lower() for key in ['timestamp', 'id', 'uuid', 'token', 'session']):
                        print(f"    ✅ 包含动态内容 - 可能是真实API响应")
                    else:
                        print(f"    ⚠️ 缺少动态内容 - 可能是静态响应")
                        
                except json.JSONDecodeError:
                    # HTML响应分析
                    print(f"    📄 HTML响应分析:")
                    
                    # 检查是否包含动态元素
                    dynamic_indicators = [
                        'timestamp', 'id=', 'uuid', 'token', 'session',
                        'data-', 'react-', 'next-', 'csrf', 'nonce'
                    ]
                    
                    found_dynamic = [ind for ind in dynamic_indicators if ind in content.lower()]
                    if found_dynamic:
                        print(f"    ✅ 包含动态元素: {found_dynamic}")
                    else:
                        print(f"    ❌ 缺少动态元素")
                    
                    # 检查是否是错误页面
                    error_indicators = [
                        '404', 'not found', 'error', 'invalid', 'missing',
                        'page not found', 'route', 'endpoint'
                    ]
                    
                    found_errors = [err for err in error_indicators if err in content.lower()]
                    if found_errors:
                        print(f"    ❌ 包含错误指示: {found_errors}")
                    
                    # 检查是否是重定向
                    if 'redirect' in content.lower() or 'location' in content.lower():
                        print(f"    🔄 可能是重定向页面")
                    
                    # 显示内容片段
                    print(f"    📄 内容片段: {content[:200]}...")
            
            # 检查响应头
            print(f"    📋 响应头分析:")
            content_type = response.headers.get('content-type', '')
            print(f"      Content-Type: {content_type}")
            
            if 'text/html' in content_type:
                print(f"      ⚠️ HTML响应 - 可能是页面而非API")
            elif 'application/json' in content_type:
                print(f"      ✅ JSON响应 - 可能是API")
            
            # 检查缓存控制
            cache_control = response.headers.get('cache-control', '')
            if 'no-cache' in cache_control or 'must-revalidate' in cache_control:
                print(f"      ✅ 动态内容指示")
            else:
                print(f"      ⚠️ 可能是静态内容")
                
        except Exception as e:
            print(f"    ❌ 请求异常: {e}")
    
    # 3. 测试其他可能的端点
    print("\n🔍 步骤3: 测试其他可能的端点")
    
    alternative_endpoints = [
        '/api/auth/send-code',
        '/api/auth/verify-email',
        '/api/auth/request-verification',
        '/auth/send-verification-code',
        '/api/verification/send',
        '/api/email/verify'
    ]
    
    for endpoint in alternative_endpoints:
        print(f"\n  🎯 测试端点: {endpoint}")
        
        try:
            response = session.post(
                f"{ACCOUNTS_URL}{endpoint}",
                headers={
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                data=json.dumps({"email": test_email}),
                timeout=15
            )
            
            print(f"    HTTP: {response.status_code} | 大小: {len(response.content)}")
            
            if response.status_code != 404:
                content = response.content.decode('utf-8', errors='ignore')
                if content != base_content:
                    print(f"    ✅ 找到不同响应!")
                    print(f"    📄 内容片段: {content[:200]}...")
                else:
                    print(f"    ⚠️ 与基准页面相同")
            else:
                print(f"    ❌ 端点不存在")
                
        except Exception as e:
            print(f"    ❌ 异常: {e}")
    
    # 4. 检查是否存在真正的API调用
    print("\n🔍 步骤4: 检查页面中的真实API调用")
    
    # 从注册页面中查找真实的API调用
    api_patterns = [
        r'fetch\(["\']([^"\']+)["\']',
        r'post\(["\']([^"\']+)["\']',
        r'axios\.post\(["\']([^"\']+)["\']',
        r'api:\s*["\']([^"\']+)["\']',
        r'endpoint:\s*["\']([^"\']+)["\']'
    ]
    
    found_apis = set()
    for pattern in api_patterns:
        matches = re.findall(pattern, base_content, re.IGNORECASE)
        for match in matches:
            if 'api' in match.lower() or 'auth' in match.lower():
                found_apis.add(match)
                print(f"  📍 发现API: {match}")
    
    if not found_apis:
        print(f"  ❌ 未发现明显的API调用")
    
    print(f"\n🎯 结论分析:")
    print(f"  - 如果所有API响应都与基准页面相同，说明端点不存在")
    print(f"  - 如果响应缺少动态内容，说明可能是静态页面")
    print(f"  - 需要找到真正的API端点才能发送邮件")
    
    return True

def main():
    deep_analyze_otp()
    
    print("\n" + "=" * 60)
    print("🎯 深度分析完成!")
    print("💡 根据分析结果确定下一步行动:")
    print("  - 如果确认是静态页面，需要找到真正的API端点")
    print("  - 如果端点不存在，需要分析浏览器真实请求")
    print("  - 如果请求格式错误，需要修正请求参数")

if __name__ == "__main__":
    main()
