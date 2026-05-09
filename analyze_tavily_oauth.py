#!/usr/bin/env python3
"""
分析Tavily的Microsoft OAuth流程
找到真正的注册入口和验证码发送机制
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
from core.base_captcha import create_captcha_solver


def analyze_tavily_oauth_flow():
    """分析Tavily的OAuth流程"""
    print("🔍 分析Tavily的Microsoft OAuth流程")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 1. 直接访问Tavily主页，寻找真正的注册入口
        print("Step 1: 访问Tavily主页寻找注册入口...")
        
        r1 = executor.get("https://app.tavily.com")
        
        if r1.status_code == 200:
            print("✅ 成功访问Tavily主页")
            
            # 保存主页内容
            with open("tavily_homepage_detailed.html", "w", encoding="utf-8") as f:
                f.write(r1.text)
            
            # 查找注册相关的链接和按钮
            homepage_content = r1.text
            
            # 查找注册相关的JavaScript代码
            js_patterns = [
                r'window\.location\s*=\s*["\']([^"\']*signup[^"\']*)["\']',
                r'window\.location\s*=\s*["\']([^"\']*register[^"\']*)["\']',
                r'window\.location\s*=\s*["\']([^"\']*auth[^"\']*)["\']',
                r'href\s*=\s*["\']([^"\']*signup[^"\']*)["\']',
                r'href\s*=\s*["\']([^"\']*register[^"\']*)["\']',
                r'data-[a-z-]*\s*=\s*["\']([^"\']*signup[^"\']*)["\']',
            ]
            
            signup_links = []
            for pattern in js_patterns:
                matches = re.findall(pattern, homepage_content, re.IGNORECASE)
                signup_links.extend(matches)
            
            print(f"📋 找到注册相关链接: {list(set(signup_links))}")
            
            # 查找Microsoft OAuth相关配置
            oauth_patterns = [
                r'microsoft[^"\']*',
                r'azure[^"\']*',
                r'login\.microsoftonline\.com[^"\']*',
                r'oauth[^"\']*',
                r'client_id[^"\']*',
            ]
            
            oauth_info = []
            for pattern in oauth_patterns:
                matches = re.findall(pattern, homepage_content, re.IGNORECASE)
                oauth_info.extend(matches)
            
            print(f"📋 OAuth相关信息: {list(set(oauth_info))}")
            
            # 2. 尝试找到真正的注册入口
            print("\nStep 2: 寻找真正的注册入口...")
            
            # 常见的注册入口
            possible_signup_urls = [
                "https://app.tavily.com/api/auth/signin",
                "https://app.tavily.com/api/auth/signup", 
                "https://app.tavily.com/auth/signin",
                "https://app.tavily.com/auth/signup",
                "https://app.tavily.com/login",
                "https://app.tavily.com/register",
            ]
            
            # 添加从主页中找到的链接
            for link in signup_links:
                if link.startswith('http'):
                    possible_signup_urls.append(link)
                elif link.startswith('/'):
                    possible_signup_urls.append("https://app.tavily.com" + link)
            
            for i, url in enumerate(possible_signup_urls):
                print(f"\n--- 测试注册入口 {i+1}/{len(possible_signup_urls)}: {url} ---")
                
                try:
                    r = executor.get(url)
                    print(f"  响应状态: {r.status_code}")
                    
                    if r.status_code == 200:
                        print("  ✅ 找到有效页面!")
                        
                        # 分析页面内容
                        content = r.text.lower()
                        
                        # 检查是否包含OAuth相关内容
                        oauth_keywords = ['microsoft', 'azure', 'oauth', 'login.microsoftonline.com']
                        found_oauth = [kw for kw in oauth_keywords if kw in content]
                        
                        if found_oauth:
                            print(f"  🎯 包含OAuth: {found_oauth}")
                        
                        # 检查是否包含注册相关内容
                        signup_keywords = ['sign up', 'register', 'create account', 'email', 'password']
                        found_signup = [kw for kw in signup_keywords if kw in content]
                        
                        if found_signup:
                            print(f"  🎯 包含注册: {found_signup}")
                        
                        # 保存页面用于进一步分析
                        with open(f"tavily_signup_page_{i+1}.html", "w", encoding="utf-8") as f:
                            f.write(r.text)
                        
                        return {
                            'success': True,
                            'url': url,
                            'oauth_found': found_oauth,
                            'signup_found': found_signup,
                            'content': r.text
                        }
                    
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
            
            # 3. 分析Microsoft OAuth流程
            print("\nStep 3: 分析Microsoft OAuth流程...")
            
            # 基于之前的分析，我们知道Tavily使用Microsoft OAuth
            # 让我们尝试直接通过OAuth流程注册
            
            # Microsoft OAuth配置
            microsoft_client_id = "3f026981-b1b0-4305-b12f-e60015126b8c"  # 从响应中提取
            redirect_uri = "https://auth.tavily.com/login/callback"
            
            oauth_params = {
                "client_id": microsoft_client_id,
                "response_type": "code",
                "redirect_uri": redirect_uri,
                "response_mode": "query",
                "scope": "openid profile email",
                "state": secrets.token_urlsafe(32),
                "nonce": secrets.token_urlsafe(32),
            }
            
            oauth_url = f"https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
            
            print(f"🔄 尝试Microsoft OAuth流程...")
            print(f"  OAuth URL: {oauth_url}")
            print(f"  参数: {oauth_params}")
            
            r3 = executor.get(oauth_url, params=oauth_params)
            
            print(f"  OAuth响应状态: {r3.status_code}")
            
            if r3.status_code == 200:
                print("  ✅ 成功访问Microsoft OAuth!")
                
                # 保存OAuth页面
                with open("tavily_microsoft_oauth.html", "w", encoding="utf-8") as f:
                    f.write(r3.text)
                
                # 分析OAuth页面，查找注册选项
                oauth_content = r3.text.lower()
                
                # 查找"创建账户"或"注册"选项
                signup_patterns = [
                    r'create account',
                    r'sign up',
                    r'register',
                    r'new account',
                    r'get a new account',
                ]
                
                found_signup_options = []
                for pattern in signup_patterns:
                    if pattern in oauth_content:
                        found_signup_options.append(pattern)
                
                if found_signup_options:
                    print(f"  🎯 发现注册选项: {found_signup_options}")
                    
                    # 查找注册相关的链接或按钮
                    signup_link_patterns = [
                        r'href=["\']([^"\']*create[^"\']*)["\']',
                        r'href=["\']([^"\']*signup[^"\']*)["\']',
                        r'onclick=["\']([^"\']*create[^"\']*)["\']',
                        r'id=["\']([^"\']*create[^"\']*)["\']',
                    ]
                    
                    signup_links = []
                    for pattern in signup_link_patterns:
                        matches = re.findall(pattern, r3.text, re.IGNORECASE)
                        signup_links.extend(matches)
                    
                    if signup_links:
                        print(f"  📋 注册链接: {list(set(signup_links))}")
                        return {
                            'success': True,
                            'method': 'microsoft_oauth',
                            'signup_options': found_signup_options,
                            'signup_links': signup_links,
                            'oauth_url': oauth_url
                        }
                
                print("  ⚠️ 未发现明显的注册选项")
                return {
                    'success': True,
                    'method': 'microsoft_oauth',
                    'note': 'OAuth页面访问成功，但未发现注册选项'
                }
            
            else:
                print(f"  ❌ OAuth访问失败: {r3.status_code}")
                return False
        
        else:
            print(f"❌ 无法访问Tavily主页: {r1.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ 分析过程异常: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def test_direct_tavily_registration():
    """测试直接Tavily注册API"""
    print("\n🧪 测试直接Tavily注册API")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 尝试可能的直接注册API
        direct_apis = [
            "https://app.tavily.com/api/auth/register",
            "https://app.tavily.com/api/users/register",
            "https://api.tavily.com/register",
            "https://api.tavily.com/auth/register",
        ]
        
        for api_url in direct_apis:
            print(f"\n🔄 测试API: {api_url}")
            
            try:
                # 尝试不同的注册数据格式
                test_data_formats = [
                    # 格式1: 简单邮箱密码
                    {"email": "test@example.com", "password": "TestPassword123!"},
                    
                    # 格式2: 包含用户信息
                    {"email": "test@example.com", "password": "TestPassword123!", "name": "Test User"},
                    
                    # 格式3: JSON格式
                    json.dumps({"email": "test@example.com", "password": "TestPassword123!"}),
                    
                    # 格式4: 表单格式
                    "email=test@example.com&password=TestPassword123!",
                ]
                
                for i, data in enumerate(test_data_formats):
                    try:
                        if isinstance(data, str):
                            if data.startswith('{'):
                                # JSON格式
                                r = executor.post(api_url, json=json.loads(data))
                            else:
                                # 表单格式
                                r = executor.post(api_url, data=data)
                        else:
                            # 字典格式
                            r = executor.post(api_url, json=data)
                        
                        print(f"  格式{i+1}响应: {r.status_code}")
                        
                        if r.status_code in [200, 201]:
                            print(f"  🎯 成功! {r.text}")
                            return True
                        elif r.status_code == 400:
                            try:
                                error_data = r.json()
                                print(f"  错误信息: {error_data}")
                            except:
                                print(f"  错误响应: {r.text[:200]}...")
                        
                    except Exception as e:
                        print(f"  格式{i+1}异常: {e}")
                        continue
                        
            except Exception as e:
                print(f"  ❌ API测试异常: {e}")
                continue
        
        return False
        
    except Exception as e:
        print(f"❌ 直接API测试异常: {e}")
        return False


def main():
    """主函数"""
    print("🎯 Tavily OAuth流程分析器")
    print("=" * 60)
    
    result1 = analyze_tavily_oauth_flow()
    result2 = test_direct_tavily_registration()
    
    if result1:
        print("\n✅ 找到了Tavily的注册流程!")
        if result1.get('method') == 'microsoft_oauth':
            print("💡 Tavily使用Microsoft OAuth注册")
            print("🔧 需要通过Microsoft账户创建流程")
        return 0
    elif result2:
        print("\n✅ 找到了直接注册API!")
        return 0
    else:
        print("\n❌ 未找到有效的注册方法")
        return 1


if __name__ == "__main__":
    sys.exit(main())
