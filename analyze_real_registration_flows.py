#!/usr/bin/env python3
"""
分析真实的注册流程
基于正确的浏览器headers访问可用的网站
"""
import requests
import re
import json
import time


def analyze_cerebras_flow():
    """分析Cerebras注册流程"""
    print("🔍 分析Cerebras注册流程")
    print("=" * 60)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }
    
    try:
        # 访问主页
        r = requests.get("https://cloud.cerebras.ai", headers=headers, timeout=15)
        print(f"主页访问: {r.status_code}")
        
        if r.status_code == 200:
            content = r.text
            
            # 查找注册相关的JavaScript或链接
            patterns = [
                r'href=["\']([^"\']*signup[^"\']*)["\']',
                r'href=["\']([^"\']*register[^"\']*)["\']',
                r'window\.location\s*=\s*["\']([^"\']*)["\']',
                r'redirect\(["\']([^"\']*)["\']',
                r'onclick=["\']([^"\']*signup[^"\']*)["\']',
            ]
            
            found_links = []
            for pattern in patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_links.extend(matches)
            
            print(f"找到的注册相关链接: {found_links}")
            
            # 查找API端点
            api_patterns = [
                r'["\']([^"\']*api[^"\']*auth[^"\']*)["\']',
                r'["\']([^"\']*api[^"\']*signup[^"\']*)["\']',
                r'["\']([^"\']*stytch[^"\']*)["\']',
            ]
            
            found_apis = []
            for pattern in api_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_apis.extend(matches)
            
            print(f"找到的API端点: {found_apis}")
            
            # 查找按钮或表单
            button_patterns = [
                r'<button[^>]*>([^<]*sign[^<]*)</button>',
                r'<button[^>]*>([^<]*register[^<]*)</button>',
                r'<a[^>]*>([^<]*sign[^<]*)</a>',
                r'<a[^>]*>([^<]*register[^<]*)</a>',
            ]
            
            found_buttons = []
            for pattern in button_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_buttons.extend(matches)
            
            print(f"找到的注册按钮: {found_buttons}")
            
            # 保存页面内容供进一步分析
            with open("cerebras_real_page.html", "w", encoding="utf-8") as f:
                f.write(content)
            
            return {
                "status": "success",
                "links": found_links,
                "apis": found_apis,
                "buttons": found_buttons
            }
        
    except Exception as e:
        print(f"分析失败: {e}")
        return {"status": "failed", "error": str(e)}


def analyze_tavily_flow():
    """分析Tavily注册流程"""
    print("\n🔍 分析Tavily注册流程")
    print("=" * 60)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }
    
    try:
        # 访问主页
        r = requests.get("https://app.tavily.com", headers=headers, timeout=15)
        print(f"主页访问: {r.status_code}")
        
        if r.status_code == 200:
            content = r.text
            
            # 查找OAuth相关内容
            oauth_patterns = [
                r'auth0\.com',
                r'oauth',
                r'authorize',
                r'login',
                r'signup',
            ]
            
            found_oauth = []
            for pattern in oauth_patterns:
                if pattern in content.lower():
                    found_oauth.append(pattern)
            
            print(f"找到的OAuth相关: {found_oauth}")
            
            # 查找重定向
            redirect_patterns = [
                r'window\.location\s*=\s*["\']([^"\']*)["\']',
                r'location\.href\s*=\s*["\']([^"\']*)["\']',
                r'redirect\(["\']([^"\']*)["\']',
            ]
            
            found_redirects = []
            for pattern in redirect_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_redirects.extend(matches)
            
            print(f"找到的重定向: {found_redirects}")
            
            # 保存页面内容
            with open("tavily_real_page.html", "w", encoding="utf-8") as f:
                f.write(content)
            
            return {
                "status": "success",
                "oauth": found_oauth,
                "redirects": found_redirects
            }
        
    except Exception as e:
        print(f"分析失败: {e}")
        return {"status": "failed", "error": str(e)}


def analyze_cursor_flow():
    """分析Cursor注册流程"""
    print("\n🔍 分析Cursor注册流程")
    print("=" * 60)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }
    
    try:
        # 访问主页
        r = requests.get("https://cursor.sh", headers=headers, timeout=15)
        print(f"主页访问: {r.status_code}")
        
        if r.status_code == 200:
            content = r.text
            
            # 查找注册相关的链接和按钮
            patterns = [
                r'href=["\']([^"\']*signup[^"\']*)["\']',
                r'href=["\']([^"\']*register[^"\']*)["\']',
                r'onclick=["\']([^"\']*signup[^"\']*)["\']',
                r'<button[^>]*>([^<]*sign[^<]*)</button>',
                r'<a[^>]*>([^<]*sign[^<]*)</a>',
            ]
            
            found_elements = []
            for pattern in patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_elements.extend(matches)
            
            print(f"找到的注册元素: {found_elements}")
            
            # 查找JavaScript中的注册逻辑
            js_patterns = [
                r'signup\([^)]*\)',
                r'register\([^)]*\)',
                r'window\.open\(["\'][^"\']*signup[^"\']*["\']',
            ]
            
            found_js = []
            for pattern in js_patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                found_js.extend(matches)
            
            print(f"找到的JS注册逻辑: {found_js}")
            
            # 保存页面内容
            with open("cursor_real_page.html", "w", encoding="utf-8") as f:
                f.write(content)
            
            return {
                "status": "success",
                "elements": found_elements,
                "js_logic": found_js
            }
        
    except Exception as e:
        print(f"分析失败: {e}")
        return {"status": "failed", "error": str(e)}


def test_real_registration_attempts():
    """测试真实的注册尝试"""
    print("\n🧪 测试真实的注册尝试")
    print("=" * 60)
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Content-Type": "application/json",
    }
    
    # 测试Cerebras的Stytch API
    print("🔄 测试Cerebras Stytch API...")
    try:
        test_email = "test@example.com"
        
        # 尝试不同的认证方式
        auth_methods = [
            {"authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"},
            {"authorization": "Bearer public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"},
        ]
        
        for auth in auth_methods:
            headers.update(auth)
            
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
            
            print(f"  认证方式 {auth}: {r.status_code}")
            
            if r.status_code == 200:
                print(f"  ✅ 成功!")
                return True
            else:
                try:
                    error = r.json()
                    print(f"  ❌ 失败: {error.get('error_message', 'Unknown error')}")
                except:
                    print(f"  ❌ 失败: HTTP {r.status_code}")
    
    except Exception as e:
        print(f"  ❌ 异常: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 真实注册流程分析器")
    print("=" * 80)
    
    # 分析各平台
    cerebras_result = analyze_cerebras_flow()
    tavily_result = analyze_tavily_flow()
    cursor_result = analyze_cursor_flow()
    
    # 测试真实注册尝试
    registration_success = test_real_registration_attempts()
    
    print(f"\n📊 分析结果总结:")
    print("=" * 80)
    
    print("Cerebras:")
    if cerebras_result["status"] == "success":
        print(f"  ✅ 可访问")
        print(f"  注册相关: {cerebras_result.get('links', [])}")
        print(f"  API端点: {cerebras_result.get('apis', [])}")
    else:
        print(f"  ❌ 分析失败: {cerebras_result.get('error')}")
    
    print("\nTavily:")
    if tavily_result["status"] == "success":
        print(f"  ✅ 可访问")
        print(f"  OAuth相关: {tavily_result.get('oauth', [])}")
        print(f"  重定向: {tavily_result.get('redirects', [])}")
    else:
        print(f"  ❌ 分析失败: {tavily_result.get('error')}")
    
    print("\nCursor:")
    if cursor_result["status"] == "success":
        print(f"  ✅ 可访问")
        print(f"  注册元素: {cursor_result.get('elements', [])}")
        print(f"  JS逻辑: {cursor_result.get('js_logic', [])}")
    else:
        print(f"  ❌ 分析失败: {cursor_result.get('error')}")
    
    print(f"\n注册测试:")
    print(f"  {'✅ 成功' if registration_success else '❌ 失败'}")
    
    return 0


if __name__ == "__main__":
    exit(main())
