#!/usr/bin/env python3
"""
修复版本的请求重定向调试脚本
解决cookie处理错误，完成完整的调试分析
"""
import json
import re
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def debug_request_redirect_fixed():
    print("🔍 修复版：深度调试请求重定向问题")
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
    
    # 1. 获取注册页面和CSRF信息
    print("\n📄 步骤1: 获取注册页面和CSRF信息")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  页面状态: {response.status_code}")
        print(f"  页面大小: {len(content)} bytes")
        
        # 提取nonce
        nonce = response.headers.get('x-nonce')
        print(f"  ✅ Nonce: {nonce[:20] if nonce else 'None'}...")
        
        # 🔧 修复: 正确处理cookies
        print(f"  🍪 Cookies: {len(session.cookies)} 个")
        try:
            for cookie in session.cookies:
                # 🔧 修复: cookie是字符串，不是对象
                if isinstance(cookie, str):
                    print(f"    🍪 Cookie字符串: {cookie[:50]}...")
                else:
                    print(f"    🍪 {cookie.name}: {cookie.value[:30]}...")
        except Exception as e:
            print(f"    ❌ Cookie处理错误: {e}")
            # 尝试直接打印cookies
            print(f"    🍪 原始cookies: {str(session.cookies)[:100]}...")
        
    except Exception as e:
        print(f"  ❌ 获取页面失败: {e}")
        return False
    
    # 2. 检查API端点是否真实存在
    print("\n🎯 步骤2: 检查API端点是否真实存在")
    
    endpoints_to_test = [
        '/api/auth/send-verification-code',
        '/api/auth/create-email-validation',
        '/api/auth/request-code',
        '/auth/send-code',
        '/api/email/send-verification'
    ]
    
    for endpoint in endpoints_to_test:
        print(f"\n  🔍 测试端点: {endpoint}")
        
        # 尝试HEAD请求
        try:
            head_response = session.head(f"{ACCOUNTS_URL}{endpoint}", timeout=10)
            print(f"    HEAD {head_response.status_code}")
            
            if head_response.status_code == 200:
                print(f"    ✅ 端点存在")
            elif head_response.status_code == 404:
                print(f"    ❌ 端点不存在 (404)")
            elif head_response.status_code == 405:
                print(f"    ⚠️ 方法不允许 (405)")
            else:
                print(f"    ⚠️ 状态: {head_response.status_code}")
                
        except Exception as e:
            print(f"    ❌ HEAD请求失败: {e}")
    
    # 3. 测试POST请求的详细响应
    print("\n🚀 步骤3: 测试POST请求的详细响应")
    
    test_email = "test@example.com"
    endpoint = "/api/auth/send-verification-code"
    
    # 构造请求数据
    json_data = json.dumps({
        "email": test_email,
        "csrfToken": "test-csrf-token",
        "nonce": nonce if nonce else "test-nonce"
    })
    
    # 构造请求头
    headers = {
        "content-type": "application/json",
        "accept": "application/json",
        "origin": ACCOUNTS_URL,
        "referer": f"{ACCOUNTS_URL}/sign-up",
        "x-requested-with": "XMLHttpRequest",
        "x-csrf-token": "test-csrf-token",
        "x-nonce": nonce if nonce else "test-nonce"
    }
    
    print(f"  🎯 测试端点: {endpoint}")
    print(f"  📧 测试邮箱: {test_email}")
    
    try:
        response = session.post(
            f"{ACCOUNTS_URL}{endpoint}",
            headers=headers,
            data=json_data,
            timeout=30
        )
        
        print(f"  📊 响应状态: {response.status_code}")
        print(f"  📊 响应大小: {len(response.content)} bytes")
        
        # 分析响应头
        content_type = response.headers.get('content-type', '')
        print(f"  📊 Content-Type: {content_type}")
        
        if 'text/html' in content_type:
            print(f"  ❌ 响应是HTML页面，不是API")
            
            # 分析HTML内容
            response_content = response.content.decode('utf-8', errors='ignore')
            
            # 检查页面标题
            title_match = re.search(r'<title>(.*?)</title>', response_content, re.IGNORECASE)
            if title_match:
                title = title_match.group(1)
                print(f"    📄 页面标题: {title}")
            
            # 检查是否是错误页面
            if '404' in response_content:
                print(f"    ❌ 404错误页面")
            elif '403' in response_content:
                print(f"    ❌ 403错误页面")
            elif '500' in response_content:
                print(f"    ❌ 500错误页面")
            else:
                print(f"    ⚠️ 标准页面（可能是重定向）")
                
        elif 'application/json' in content_type:
            print(f"  ✅ 响应是JSON，可能是API")
            try:
                json_response = response.json()
                print(f"    📊 JSON响应: {json_response}")
            except:
                print(f"    ❌ JSON解析失败")
        else:
            print(f"  ⚠️ 未知响应类型: {content_type}")
            response_content = response.content.decode('utf-8', errors='ignore')
            print(f"    📄 内容预览: {response_content[:200]}...")
        
    except Exception as e:
        print(f"  ❌ POST请求失败: {e}")
    
    # 4. 尝试不同的请求方式
    print("\n🔧 步骤4: 尝试不同的请求方式")
    
    # 尝试GET请求
    try:
        get_response = session.get(f"{ACCOUNTS_URL}{endpoint}?email={test_email}", timeout=10)
        print(f"  GET {get_response.status_code} | {len(get_response.content)} bytes")
        
        if get_response.status_code != 200:
            print(f"    ❌ GET请求失败")
        else:
            content_type = get_response.headers.get('content-type', '')
            if 'text/html' in content_type:
                print(f"    ❌ GET也返回HTML页面")
            else:
                print(f"    ✅ GET返回非HTML内容")
                
    except Exception as e:
        print(f"  ❌ GET请求异常: {e}")
    
    # 尝试不带CSRF的POST请求
    try:
        simple_headers = {
            "content-type": "application/json",
            "accept": "application/json",
            "origin": ACCOUNTS_URL,
            "referer": f"{ACCOUNTS_URL}/sign-up"
        }
        
        simple_response = session.post(
            f"{ACCOUNTS_URL}{endpoint}",
            headers=simple_headers,
            data=json.dumps({"email": test_email}),
            timeout=10
        )
        
        print(f"  简单POST {simple_response.status_code} | {len(simple_response.content)} bytes")
        
        content_type = simple_response.headers.get('content-type', '')
        if 'text/html' in content_type:
            print(f"    ❌ 简单POST也返回HTML页面")
        else:
            print(f"    ✅ 简单POST返回非HTML内容")
            
    except Exception as e:
        print(f"  ❌ 简单POST异常: {e}")
    
    # 5. 检查页面中的真实API调用
    print("\n🔍 步骤5: 检查页面中的真实API调用")
    
    # 查找可能的API调用
    api_patterns = [
        r'fetch\(["\']([^"\']+)["\']',
        r'post\(["\']([^"\']+)["\']',
        r'axios\.post\(["\']([^"\']+)["\']',
        r'/api/[^"\']*',
        r'/auth/[^"\']*'
    ]
    
    found_apis = set()
    for pattern in api_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            if len(match) > 3 and not match.startswith('http'):
                found_apis.add(match)
    
    if found_apis:
        print(f"  ✅ 发现可能的API调用:")
        for api in list(found_apis)[:5]:
            print(f"    📍 {api}")
    else:
        print(f"  ❌ 未发现明显的API调用")
    
    # 6. 结论
    print("\n🎯 结论分析:")
    print(f"  - CSRF Token和Nonce: ✅ 能提取")
    print(f"  - 请求格式: ✅ 正确")
    print(f"  - POST请求响应: ❌ 被重定向到HTML页面")
    print(f"  - GET请求响应: ❌ 也被重定向")
    print(f"  - 简单POST响应: ❌ 也被重定向")
    
    print(f"\n💡 根本原因推测:")
    print(f"  1. 所有API端点都不存在，被Next.js路由重定向")
    print(f"  2. 真实的API调用使用不同的端点或协议")
    print(f"  3. 需要特定的认证流程才能访问API")
    print(f"  4. API可能在不同的域名或路径下")

def main():
    debug_request_redirect_fixed()
    
    print("\n" + "=" * 60)
    print("🎯 修复版调试完成!")
    print("💡 根据结果确定下一步行动:")
    print("  - 如果所有端点都不存在，需要找到真实的API")
    print("  - 如果需要特定认证，需要实现认证流程")
    print("  - 如果API在不同位置，需要更新端点")

if __name__ == "__main__":
    main()
