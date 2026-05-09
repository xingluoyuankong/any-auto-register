#!/usr/bin/env python3
"""
寻找无需认证的公开注册API端点
既然需要登录才能访问/api/*端点，那么注册必须使用公开端点
"""
import re
import json
import time
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def find_public_registration_api():
    print("🔍 寻找无需认证的公开注册API端点")
    print("=" * 60)
    print("策略：既然/api/*需要登录，寻找公开的注册端点")
    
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
    
    # 1. 深度分析注册页面的JavaScript
    print("\n📄 步骤1: 深度分析注册页面的JavaScript")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  页面大小: {len(content)} bytes")
        
        # 查找所有可能的注册相关API调用
        registration_patterns = [
            # 直接的API调用
            r'fetch\(["\']([^"\']*sign[^"\']*)["\']',
            r'fetch\(["\']([^"\']*register[^"\']*)["\']',
            r'fetch\(["\']([^"\']*auth[^"\']*)["\']',
            r'fetch\(["\']([^"\']*verification[^"\']*)["\']',
            r'fetch\(["\']([^"\']*code[^"\']*)["\']',
            
            # POST调用
            r'post\(["\']([^"\']*sign[^"\']*)["\']',
            r'post\(["\']([^"\']*register[^"\']*)["\']',
            r'post\(["\']([^"\']*auth[^"\']*)["\']',
            
            # axios调用
            r'axios\.post\(["\']([^"\']*sign[^"\']*)["\']',
            r'axios\.post\(["\']([^"\']*register[^"\']*)["\']',
            r'axios\.post\(["\']([^"\']*auth[^"\']*)["\']',
            
            # 表单action
            r'action=["\']([^"\']*sign[^"\']*)["\']',
            r'action=["\']([^"\']*register[^"\']*)["\']',
            r'action=["\']([^"\']*auth[^"\']*)["\']',
            
            # 通用API路径
            r'/api/[^"\']*sign[^"\']*',
            r'/api/[^"\']*register[^"\']*',
            r'/api/[^"\']*auth[^"\']*',
            r'/api/[^"\']*verification[^"\']*',
            r'/api/[^"\']*code[^"\']*',
            
            # 非api路径
            r'/[^"\']*sign[^"\']*',
            r'/[^"\']*register[^"\']*',
            r'/[^"\']*auth[^"\']*',
            r'/[^"\']*verification[^"\']*',
            r'/[^"\']*code[^"\']*'
        ]
        
        found_endpoints = set()
        for pattern in registration_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                if len(match) > 3 and not match.startswith('http'):
                    found_endpoints.add(match)
        
        if found_endpoints:
            print(f"  ✅ 发现 {len(found_endpoints)} 个可能的端点:")
            for endpoint in list(found_endpoints)[:10]:
                print(f"    📍 {endpoint}")
        else:
            print(f"  ❌ 未发现明显的端点")
        
    except Exception as e:
        print(f"  ❌ 分析页面失败: {e}")
    
    # 2. 测试常见的公开注册端点
    print("\n🎯 步骤2: 测试常见的公开注册端点")
    
    # 常见的公开端点（不需要/api前缀）
    public_endpoints = [
        '/sign-up',
        '/register',
        '/signup',
        '/auth/sign-up',
        '/auth/register',
        '/auth/signup',
        '/verification/send',
        '/verification/send-code',
        '/auth/send-verification',
        '/auth/send-code',
        '/send-verification',
        '/send-code',
        '/create-account',
        '/join',
        '/invite',
        '/request-invite',
        '/beta/sign-up',
        '/waitlist',
        '/early-access'
    ]
    
    test_email = "test@example.com"
    
    for endpoint in public_endpoints:
        print(f"\n  🎯 测试公开端点: {endpoint}")
        
        # 测试POST请求
        try:
            json_data = json.dumps({"email": test_email})
            
            response = session.post(
                f"{ACCOUNTS_URL}{endpoint}",
                headers={
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up"
                },
                data=json_data,
                timeout=15
            )
            
            print(f"    POST {response.status_code} | {len(response.content)} bytes")
            
            if response.status_code == 200:
                content_type = response.headers.get('content-type', '')
                
                if 'application/json' in content_type:
                    print(f"    ✅ 返回JSON - 可能是真实API!")
                    try:
                        json_response = response.json()
                        print(f"      📊 {json_response}")
                        
                        # 检查是否成功
                        if (json_response.get('success') or 
                            json_response.get('status') == 'success' or
                            'sent' in str(json_response).lower()):
                            print(f"    🎉 找到有效的注册端点!")
                            return endpoint
                            
                    except:
                        print(f"      ❌ JSON解析失败")
                        
                elif 'text/html' in content_type:
                    response_content = response.content.decode('utf-8', errors='ignore')
                    
                    # 检查是否是成功页面
                    if any(keyword in response_content.lower() for keyword in ['sent', 'success', 'check your email']):
                        print(f"    ✅ HTML成功页面!")
                        return endpoint
                    elif 'sign up' in response_content.lower():
                        print(f"    ⚠️ 返回注册页面")
                    else:
                        print(f"    ❌ 其他HTML页面")
                else:
                    print(f"    ⚠️ 未知内容类型: {content_type}")
                    
            elif response.status_code == 404:
                print(f"    ❌ 端点不存在")
            elif response.status_code == 405:
                print(f"    ⚠️ 方法不允许")
            elif response.status_code == 422:
                print(f"    ⚠️ 验证错误 - 端点可能存在")
            else:
                print(f"    ⚠️ 状态: {response.status_code}")
                
        except Exception as e:
            print(f"    ❌ POST请求失败: {e}")
        
        # 测试GET请求
        try:
            get_response = session.get(f"{ACCOUNTS_URL}{endpoint}", timeout=10)
            print(f"    GET {get_response.status_code} | {len(get_response.content)} bytes")
            
            if get_response.status_code == 200:
                content_type = get_response.headers.get('content-type', '')
                if 'application/json' in content_type:
                    print(f"    ✅ GET返回JSON")
                elif 'text/html' in content_type:
                    print(f"    ⚠️ GET返回HTML")
                    
        except Exception as e:
            print(f"    ❌ GET请求失败: {e}")
        
        # 添加延迟避免被限制
        time.sleep(0.5)
    
    # 3. 测试表单提交方式
    print("\n📝 步骤3: 测试表单提交方式")
    
    # 尝试直接向注册页面提交表单
    try:
        form_data = f"email={test_email}"
        
        response = session.post(
            f"{ACCOUNTS_URL}/sign-up",
            headers={
                "content-type": "application/x-www-form-urlencoded",
                "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "origin": ACCOUNTS_URL,
                "referer": f"{ACCOUNTS_URL}/sign-up"
            },
            data=form_data,
            timeout=15
        )
        
        print(f"  表单提交: {response.status_code} | {len(response.content)} bytes")
        
        if response.status_code == 200:
            response_content = response.content.decode('utf-8', errors='ignore')
            
            # 检查响应
            if any(keyword in response_content.lower() for keyword in ['sent', 'success', 'check your email', 'verification']):
                print(f"  🎉 表单提交成功!")
                return "/sign-up"
            elif 'sign up' in response_content.lower():
                print(f"  ⚠️ 仍然是注册页面")
            else:
                print(f"  ❌ 其他响应")
                
    except Exception as e:
        print(f"  ❌ 表单提交失败: {e}")
    
    # 4. 检查是否有特殊的注册流程
    print("\n🔍 步骤4: 检查是否有特殊的注册流程")
    
    # 查找页面中的特殊链接或按钮
    special_patterns = [
        r'href=["\']([^"\']*sign[^"\']*)["\']',
        r'href=["\']([^"\']*register[^"\']*)["\']',
        r'href=["\']([^"\']*join[^"\']*)["\']',
        r'href=["\']([^"\']*beta[^"\']*)["\']',
        r'href=["\']([^"\']*waitlist[^"\']*)["\']',
        r'action=["\']([^"\']*)["\']',
        r'data-action=["\']([^"\']*)["\']',
        r'onclick=["\']([^"\']*)["\']'
    ]
    
    found_actions = set()
    for pattern in special_patterns:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            if len(match) > 3 and not match.startswith('#'):
                found_actions.add(match)
    
    if found_actions:
        print(f"  ✅ 发现可能的操作:")
        for action in list(found_actions)[:5]:
            print(f"    📍 {action}")
    
    print(f"\n🎯 结论:")
    print(f"  - 所有/api/*端点都需要登录认证")
    print(f"  - 需要找到公开的注册端点")
    print(f"  - 可能使用表单提交或特殊端点")
    
    return None

def main():
    endpoint = find_public_registration_api()
    
    print("\n" + "=" * 60)
    if endpoint:
        print(f"🎯 找到公开注册端点: {endpoint}")
        print("✅ 需要更新代码使用此端点")
    else:
        print("🎯 未找到公开注册端点")
        print("💡 可能需要:")
        print("  1. 使用浏览器自动化工具")
        print("  2. 分析真实的用户交互流程")
        print("  3. 检查是否有隐藏的API调用")

if __name__ == "__main__":
    main()
