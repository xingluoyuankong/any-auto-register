#!/usr/bin/env python3
"""
找到真正的Grok API调用方式
分析浏览器真实网络请求模式
"""
import re
import json
import time
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def find_real_api():
    print("🔍 找到真正的Grok API调用方式")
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
    
    # 1. 获取注册页面并深度分析JavaScript
    print("\n📄 步骤1: 深度分析JavaScript代码")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  页面大小: {len(content)} bytes")
        
        # 查找所有JavaScript文件
        js_patterns = [
            r'src=["\']([^"\']*\.js)["\']',
            r'["\']([^"\']*\.js)["\']',
            r'_next/static/([^"\']*\.js)',
            r'/_next/static/chunks/([^"\']*\.js)'
        ]
        
        js_files = set()
        for pattern in js_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                if '.js' in match and not match.startswith('http'):
                    if match.startswith('/'):
                        js_files.add(match)
                    else:
                        js_files.add(f'/{match}')
        
        print(f"  📁 发现JS文件: {len(js_files)}")
        
        # 分析主要的JS文件
        for js_file in list(js_files)[:5]:  # 限制分析数量
            print(f"\n  🔍 分析JS文件: {js_file}")
            try:
                js_response = session.get(f'{ACCOUNTS_URL}{js_file}', timeout=10)
                js_content = js_response.content.decode('utf-8', errors='ignore')
                
                # 查找API调用模式
                api_patterns = [
                    r'fetch\(["\']([^"\']+)["\']',
                    r'post\(["\']([^"\']+)["\']',
                    r'axios\.post\(["\']([^"\']+)["\']',
                    r'request\(["\']([^"\']+)["\']',
                    r'/api/[^"\']*',
                    r'/auth/[^"\']*',
                    r'send.*code',
                    r'verify.*email',
                    r'create.*validation'
                ]
                
                found_apis = set()
                for pattern in api_patterns:
                    matches = re.findall(pattern, js_content, re.IGNORECASE)
                    for match in matches:
                        if len(match) > 3 and not match.startswith('http'):
                            found_apis.add(match)
                
                if found_apis:
                    print(f"    📍 发现API: {found_apis}")
                
                # 查找表单提交
                form_patterns = [
                    r'action=["\']([^"\']+)["\']',
                    r'method=["\']([^"\']+)["\']',
                    r'enctype=["\']([^"\']+)["\']'
                ]
                
                for pattern in form_patterns:
                    matches = re.findall(pattern, js_content, re.IGNORECASE)
                    if matches:
                        print(f"    📋 表单属性: {matches}")
                
                # 查找邮件发送相关代码
                email_keywords = [
                    'email', 'send', 'code', 'verify', 'validation',
                    'otp', 'confirmation', 'verification'
                ]
                
                for keyword in email_keywords:
                    if keyword in js_content.lower():
                        # 查找相关函数
                        func_pattern = rf'(?:function|const|let|var)\s+\w*{keyword}\w*\s*\([^)]*\)\s*{{([^}}]*)}}'
                        func_matches = re.findall(func_pattern, js_content, re.IGNORECASE)
                        if func_matches:
                            print(f"    🔧 发现{keyword}相关函数: {len(func_matches)}个")
                            
            except Exception as e:
                print(f"    ❌ 分析失败: {e}")
                
    except Exception as e:
        print(f"  ❌ 获取页面失败: {e}")
    
    # 2. 测试可能的隐藏端点
    print("\n🎯 步骤2: 测试可能的隐藏端点")
    
    # 基于Next.js常见的API模式
    hidden_endpoints = [
        '/api/auth/signup',
        '/api/auth/register',
        '/api/auth/verify',
        '/api/auth/confirm',
        '/api/auth/validate',
        '/api/signup',
        '/api/register',
        '/api/verify',
        '/api/confirm',
        '/api/validate',
        # Next.js API路由
        '/api/auth/send',
        '/api/auth/verify-email',
        '/api/auth/request-otp',
        '/api/auth/send-otp',
        # 可能的GraphQL端点
        '/api/graphql',
        '/graphql',
        '/api/trpc',
        # 可能的旧端点
        '/auth/send-code',
        '/auth/verify-email',
        '/auth/request-code',
        '/auth/create-validation'
    ]
    
    test_email = "test@example.com"
    
    for endpoint in hidden_endpoints:
        print(f"\n  🎯 测试隐藏端点: {endpoint}")
        
        # 测试多种请求方法
        methods = [
            ("POST", json.dumps({"email": test_email})),
            ("POST", f"email={test_email}"),
            ("GET", ""),
            ("PUT", json.dumps({"email": test_email})),
            ("PATCH", json.dumps({"email": test_email}))
        ]
        
        for method, data in methods:
            try:
                if method == "GET":
                    response = session.get(f'{ACCOUNTS_URL}{endpoint}', timeout=10)
                else:
                    headers = {"content-type": "application/json"} if data.startswith('{') else {}
                    response = session.request(method, f'{ACCOUNTS_URL}{endpoint}', 
                                             headers=headers, data=data, timeout=10)
                
                if response.status_code != 404 and response.status_code != 405:
                    content = response.content.decode('utf-8', errors='ignore')
                    
                    # 检查是否是API响应（不是HTML页面）
                    if (not content.startswith('<!DOCTYPE') and 
                        len(content) < 10000 and 
                        response.status_code == 200):
                        
                        print(f"    ✅ {method}: {response.status_code} - 可能是真实API!")
                        print(f"    📊 响应: {content[:200]}...")
                        
                        # 尝试解析JSON
                        try:
                            json_resp = response.json()
                            print(f"    📊 JSON: {json_resp}")
                        except:
                            pass
                    elif response.status_code == 200:
                        print(f"    ⚠️ {method}: {response.status_code} - HTML页面")
                    else:
                        print(f"    ❌ {method}: {response.status_code}")
                        
            except Exception as e:
                print(f"    ❌ {method}: 异常 {e}")
    
    # 3. 检查是否有CSRF保护
    print("\n🔐 步骤3: 检查CSRF保护机制")
    
    try:
        # 查找CSRF token
        csrf_patterns = [
            r'csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'nonce["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'token["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'_csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'x-csrf-token["\']?\s*[:=]\s*["\']([^"\']+)["\']'
        ]
        
        for pattern in csrf_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            if matches:
                print(f"  🔐 发现CSRF相关: {matches}")
        
        # 检查响应头中的安全信息
        security_headers = [
            'x-csrf-token', 'x-nonce', 'x-frame-options',
            'content-security-policy', 'x-content-type-options'
        ]
        
        for header in security_headers:
            if header in response.headers:
                print(f"  🛡️ 安全头: {header}: {response.headers[header][:100]}")
                
    except Exception as e:
        print(f"  ❌ CSRF检查失败: {e}")
    
    print(f"\n🎯 结论:")
    print(f"  - 如果没有找到真实的API端点，可能需要:")
    print(f"    1. 分析浏览器开发者工具的网络请求")
    print(f"    2. 检查是否有动态生成的端点")
    print(f"    3. 确认是否需要特殊的认证流程")
    print(f"    4. 检查是否使用了WebSocket或其他协议")

def main():
    find_real_api()
    
    print("\n" + "=" * 60)
    print("🎯 真实API分析完成!")
    print("💡 下一步:")
    print("  - 如果找到真实端点，更新代码使用正确端点")
    print("  - 如果没有找到，需要手动分析浏览器请求")

if __name__ == "__main__":
    main()
