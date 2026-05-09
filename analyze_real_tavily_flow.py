#!/usr/bin/env python3
"""
分析Tavily真实注册流程
发现真正的注册机制
"""
import os
import sys
import json
import re
import secrets
import base64
import hashlib
import urllib.parse
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor


def analyze_real_tavily_flow():
    """分析Tavily真实注册流程"""
    print("🔍 分析Tavily真实注册流程")
    print("=" * 60)
    
    # Tavily配置
    AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
    AUTH0_BASE = "https://auth.tavily.com"
    APP_BASE = "https://app.tavily.com"
    REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
    TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
    
    try:
        executor = ProtocolExecutor()
        
        # 1. 直接访问Tavily主页，看如何开始注册
        print("Step 1: 访问Tavily主页...")
        r1 = executor.get(APP_BASE)
        
        if r1.status_code == 200:
            print("✅ 成功访问Tavily主页")
            
            # 保存主页内容
            with open("tavily_homepage.html", "w", encoding="utf-8") as f:
                f.write(r1.text)
            
            # 分析主页内容，查找注册入口
            homepage_content = r1.text
            
            # 查找注册相关的链接和按钮
            signup_patterns = [
                r'href=["\']([^"\']*signup[^"\']*)["\']',
                r'href=["\']([^"\']*register[^"\']*)["\']',
                r'href=["\']([^"\']*auth[^"\']*)["\']',
                r'onclick=["\']([^"\']*signup[^"\']*)["\']',
                r'data-action=["\']([^"\']*signup[^"\']*)["\']',
            ]
            
            signup_links = []
            for pattern in signup_patterns:
                matches = re.findall(pattern, homepage_content, re.IGNORECASE)
                signup_links.extend(matches)
            
            print(f"📋 找到注册相关链接: {list(set(signup_links))}")
            
            # 查找JavaScript中的注册逻辑
            js_patterns = [
                r'window\.location\s*=\s*["\']([^"\']+)["\']',
                r'fetch\(["\']([^"\']*signup[^"\']*)["\']',
                r'fetch\(["\']([^"\']*auth[^"\']*)["\']',
            ]
            
            js_endpoints = []
            for pattern in js_patterns:
                matches = re.findall(pattern, homepage_content, re.IGNORECASE)
                js_endpoints.extend(matches)
            
            print(f"📋 JavaScript中的端点: {list(set(js_endpoints))}")
            
            # 2. 尝试直接访问注册页面
            possible_signup_urls = [
                f"{APP_BASE}/signup",
                f"{APP_BASE}/register", 
                f"{APP_BASE}/auth/signup",
                f"{AUTH0_BASE}/signup",
                f"{AUTH0_BASE}/u/signup",
            ]
            
            # 添加从主页中找到的链接
            for link in signup_links + js_endpoints:
                if link.startswith('http'):
                    possible_signup_urls.append(link)
                elif link.startswith('/'):
                    if 'tavily.com' in link:
                        possible_signup_urls.append("https://app.tavily.com" + link)
                    else:
                        possible_signup_urls.append(AUTH0_BASE + link)
            
            print(f"\n🔄 测试 {len(possible_signup_urls)} 个可能的注册页面...")
            
            for i, url in enumerate(possible_signup_urls):
                print(f"\n--- 测试注册页面 {i+1}/{len(possible_signup_urls)}: {url} ---")
                
                try:
                    r = executor.get(url)
                    print(f"  响应状态: {r.status_code}")
                    
                    if r.status_code == 200:
                        print("  ✅ 找到有效页面!")
                        
                        # 分析页面内容
                        content = r.text.lower()
                        
                        # 检查是否包含注册表单
                        if 'email' in content and ('password' in content or 'signup' in content):
                            print("  🎯 包含注册表单!")
                            
                            # 查找表单action
                            form_actions = re.findall(r'action=["\']([^"\']+)["\']', r.text, re.IGNORECASE)
                            print(f"  表单action: {form_actions}")
                            
                            # 保存页面用于进一步分析
                            with open(f"tavily_signup_page_{i+1}.html", "w", encoding="utf-8") as f:
                                f.write(r.text)
                            
                            return {
                                'success': True,
                                'url': url,
                                'form_actions': form_actions,
                                'content': r.text
                            }
                        else:
                            print("  ⚠️ 不包含注册表单")
                    
                    elif r.status_code == 302:
                        location = r.headers.get('location', '')
                        print(f"  🔄 重定向到: {location}")
                        
                        # 跟随重定向
                        try:
                            r2 = executor.get(location)
                            if r2.status_code == 200:
                                print("  ✅ 重定向后找到有效页面!")
                                return {
                                    'success': True,
                                    'url': location,
                                    'redirect_from': url,
                                    'content': r2.text
                                }
                        except:
                            pass
                    
                    else:
                        print(f"  ❌ 失败: {r.status_code}")
                        
                except Exception as e:
                    print(f"  ❌ 访问异常: {e}")
                    continue
            
            # 3. 如果没有找到注册页面，尝试直接通过Auth0
            print(f"\n🔄 尝试直接通过Auth0注册...")
            
            # 直接访问Auth0注册页面
            auth0_signup_url = f"{AUTH0_BASE}/u/signup?client={AUTH0_CLIENT_ID}"
            r = executor.get(auth0_signup_url)
            
            if r.status_code == 200:
                print("✅ 找到Auth0注册页面!")
                
                # 保存页面
                with open("tavily_auth0_signup.html", "w", encoding="utf-8") as f:
                    f.write(r.text)
                
                return {
                    'success': True,
                    'url': auth0_signup_url,
                    'type': 'auth0_direct',
                    'content': r.text
                }
            
            print("❌ 未找到有效的注册页面")
            return False
            
        else:
            print(f"❌ 无法访问Tavily主页: {r1.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ 分析过程异常: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def test_alternative_registration():
    """测试其他可能的注册方式"""
    print("\n🧪 测试其他注册方式")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 1. 尝试直接API注册
        print("1. 尝试直接API注册...")
        
        api_endpoints = [
            "https://app.tavily.com/api/auth/register",
            "https://app.tavily.com/api/users/register", 
            "https://app.tavily.com/api/signup",
            "https://api.tavily.com/register",
        ]
        
        for endpoint in api_endpoints:
            try:
                print(f"  测试端点: {endpoint}")
                
                data = {
                    "email": "test@example.com",
                    "password": "TestPassword123!",
                    "name": "Test User"
                }
                
                r = executor.post(endpoint, json=data)
                print(f"    响应: {r.status_code}")
                
                if r.status_code in [200, 201]:
                    print(f"    🎯 成功! {r.text}")
                    return True
                else:
                    print(f"    失败: {r.text[:100]}...")
                    
            except Exception as e:
                print(f"    异常: {e}")
                continue
        
        # 2. 尝试GraphQL注册
        print("2. 尝试GraphQL注册...")
        
        graphql_query = """
        mutation {
            register(email: "test@example.com", password: "TestPassword123!") {
                token
                user {
                    id
                    email
                }
            }
        }
        """
        
        graphql_endpoints = [
            "https://app.tavily.com/api/graphql",
            "https://api.tavily.com/graphql",
        ]
        
        for endpoint in graphql_endpoints:
            try:
                print(f"  测试GraphQL端点: {endpoint}")
                
                data = {"query": graphql_query}
                
                r = executor.post(endpoint, json=data)
                print(f"    响应: {r.status_code}")
                
                if r.status_code == 200:
                    print(f"    🎯 GraphQL成功! {r.text}")
                    return True
                else:
                    print(f"    失败: {r.text[:100]}...")
                    
            except Exception as e:
                print(f"    异常: {e}")
                continue
        
        return False
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        return False


def main():
    """主函数"""
    print("🎯 Tavily真实注册流程分析器")
    print("=" * 60)
    
    result1 = analyze_real_tavily_flow()
    result2 = test_alternative_registration()
    
    if result1 or result2:
        print("\n✅ 找到了真实的注册流程!")
        if result1:
            print(f"注册页面: {result1.get('url', 'N/A')}")
        return 0
    else:
        print("\n❌ 未找到有效的注册流程")
        return 1


if __name__ == "__main__":
    sys.exit(main())
