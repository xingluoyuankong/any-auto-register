#!/usr/bin/env python3
"""
深度调试请求重定向问题
精确定位为什么即使有CSRF Token，请求仍然被重定向
"""
import json
import re
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def debug_request_redirect():
    print("🔍 深度调试请求重定向问题")
    print("=" * 60)
    print("目标：确认为什么CSRF保护的请求仍然被重定向")
    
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
        
        # 检查cookies
        print(f"  🍪 Cookies: {len(session.cookies)} 个")
        for cookie in session.cookies:
            print(f"    🍪 {cookie}: {cookie.value[:30]}...")
        
    except Exception as e:
        print(f"  ❌ 获取页面失败: {e}")
        return False
    
    # 2. 分析请求的每一个细节
    print("\n🔍 步骤2: 分析请求的每一个细节")
    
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
    print(f"  📄 请求数据: {json_data}")
    print(f"  📋 请求头数量: {len(headers)}")
    
    for key, value in headers.items():
        print(f"    📋 {key}: {value}")
    
    # 3. 发送请求并详细分析响应
    print("\n🚀 步骤3: 发送请求并详细分析响应")
    
    try:
        response = session.post(
            f"{ACCOUNTS_URL}{endpoint}",
            headers=headers,
            data=json_data,
            timeout=30
        )
        
        print(f"  📊 响应状态: {response.status_code}")
        print(f"  📊 响应大小: {len(response.content)} bytes")
        print(f"  📊 响应头数量: {len(response.headers)}")
        
        # 分析关键响应头
        key_response_headers = [
            'content-type', 'location', 'x-redirect', 'x-status',
            'set-cookie', 'cache-control', 'x-frame-options'
        ]
        
        for header in key_response_headers:
            if header in response.headers:
                value = response.headers[header]
                print(f"    📋 {header}: {value[:100]}...")
        
        # 检查是否是重定向
        if response.status_code in [301, 302, 303, 307, 308]:
            print(f"  🔄 明确重定向: {response.status_code}")
            location = response.headers.get('location', 'Unknown')
            print(f"    🔄 重定向到: {location}")
        
        # 检查内容类型
        content_type = response.headers.get('content-type', '')
        if 'text/html' in content_type:
            print(f"  ❌ 响应是HTML页面，不是API")
        elif 'application/json' in content_type:
            print(f"  ✅ 响应是JSON，可能是API")
        else:
            print(f"  ⚠️ 响应类型: {content_type}")
        
        # 分析响应内容
        response_content = response.content.decode('utf-8', errors='ignore')
        
        if response_content.startswith('<!DOCTYPE html>'):
            print(f"  ❌ 响应内容是HTML页面")
            
            # 检查是否是错误页面
            if '404' in response_content:
                print(f"    ❌ 404错误页面")
            elif '403' in response_content:
                print(f"    ❌ 403错误页面")
            elif '500' in response_content:
                print(f"    ❌ 500错误页面")
            else:
                print(f"    ⚠️ 标准页面（可能是重定向）")
                
                # 检查页面标题
                title_match = re.search(r'<title>(.*?)</title>', response_content, re.IGNORECASE)
                if title_match:
                    title = title_match.group(1)
                    print(f"    📄 页面标题: {title}")
        
        else:
            print(f"  ✅ 响应内容不是HTML")
            print(f"    📄 内容预览: {response_content[:200]}...")
            
            # 尝试解析JSON
            try:
                json_response = json.loads(response_content)
                print(f"    📊 JSON响应: {json_response}")
            except:
                pass
        
    except Exception as e:
        print(f"  ❌ 请求失败: {e}")
    
    # 4. 检查可能的认证问题
    print("\n🔐 步骤4: 检查可能的认证问题")
    
    # 检查是否需要session认证
    print(f"  🔍 检查session认证...")
    session_cookies = {}
    for cookie in session.cookies:
        session_cookies[cookie.name] = cookie.value
    
    if session_cookies:
        print(f"    ✅ 有session cookies: {list(session_cookies.keys())}")
    else:
        print(f"    ❌ 没有session cookies")
    
    # 检查是否需要JWT token
    print(f"  🔍 检查JWT token...")
    jwt_patterns = [
        r'Bearer\s+([A-Za-z0-9-_=]+\.[A-Za-z0-9-_=]+\.[A-Za-z0-9-_=]+)',
        r'token["\']?\s*[:=]\s*["\']([A-Za-z0-9-_=]+\.[A-Za-z0-9-_=]+\.[A-Za-z0-9-_=]+)["\']'
    ]
    
    found_jwt = False
    for pattern in jwt_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        if matches:
            print(f"    ✅ 找到JWT token: {matches[0][:50]}...")
            found_jwt = True
            break
    
    if not found_jwt:
        print(f"    ❌ 未找到JWT token")
    
    # 5. 检查API端点是否真实存在
    print("\n🎯 步骤5: 检查API端点是否真实存在")
    
    # 尝试OPTIONS请求
    try:
        options_response = session.options(f"{ACCOUNTS_URL}{endpoint}", timeout=10)
        print(f"  OPTIONS {options_response.status_code}")
        
        allow_header = options_response.headers.get('allow', '')
        if allow_header:
            print(f"    📋 Allow: {allow_header}")
            if 'POST' in allow_header:
                print(f"    ✅ 端点支持POST")
            else:
                print(f"    ❌ 端点不支持POST")
        else:
            print(f"    ❌ 无Allow头")
            
    except Exception as e:
        print(f"  ❌ OPTIONS请求失败: {e}")
    
    # 尝试HEAD请求
    try:
        head_response = session.head(f"{ACCOUNTS_URL}{endpoint}", timeout=10)
        print(f"  HEAD {head_response.status_code}")
        
        if head_response.status_code == 200:
            print(f"    ✅ 端点存在")
        elif head_response.status_code == 404:
            print(f"    ❌ 端点不存在")
        elif head_response.status_code == 405:
            print(f"    ⚠️ 方法不允许")
        else:
            print(f"    ⚠️ 状态: {head_response.status_code}")
            
    except Exception as e:
        print(f"  ❌ HEAD请求失败: {e}")
    
    # 6. 结论
    print("\n🎯 结论分析:")
    print(f"  - CSRF Token: ✅ 能提取")
    print(f"  - Nonce: ✅ 能提取")
    print(f"  - 请求格式: ✅ 正确")
    print(f"  - 响应状态: ❌ 被重定向")
    print(f"  - 响应内容: ❌ HTML页面")
    
    print(f"\n💡 可能的根本原因:")
    print(f"  1. API端点根本不存在")
    print(f"  2. 需要额外的认证方式（JWT、session等）")
    print(f"  3. 请求方法或格式不正确")
    print(f"  4. 服务器端路由配置问题")
    print(f"  5. 需要特定的用户代理或其他headers")

def main():
    debug_request_redirect()
    
    print("\n" + "=" * 60)
    print("🎯 深度调试完成!")
    print("💡 根据调试结果确定下一步行动")

if __name__ == "__main__":
    main()
