#!/usr/bin/env python3
"""
诊断邮件发送问题
验证Grok是否真正发送了邮件，以及邮箱服务状态
"""
import time
import re
import json
import random
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def test_email_delivery():
    print("🔍 诊断邮件发送问题")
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
    
    # 1. 初始化会话
    print("\n📋 步骤1: 初始化会话")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        print(f"  注册页面状态: {response.status_code}")
        
        if response.status_code != 200:
            print("  ❌ 会话初始化失败")
            return False
            
    except Exception as e:
        print(f"  ❌ 会话初始化异常: {e}")
        return False
    
    # 2. 测试多个邮箱服务
    print("\n📧 步骤2: 测试多个邮箱服务")
    
    test_emails = [
        # 常用邮箱服务
        "test@gmail.com",
        "test@yahoo.com", 
        "test@outlook.com",
        "test@icloud.com",
        # 临时邮箱服务
        "test@10minutemail.com",
        "test@tempmail.org",
        "test@guerrillamail.com",
        # 用户使用的邮箱类型
        "test@asia.com",
        "test@example.com"
    ]
    
    api_endpoint = "/api/auth/send-verification-code"
    
    for email in test_emails:
        print(f"\n  🎯 测试邮箱: {email}")
        
        try:
            # 发送OTP请求
            json_data = json.dumps({"email": email})
            
            response = session.post(
                f"{ACCOUNTS_URL}{api_endpoint}",
                headers={
                    "content-type": "application/json",
                    "accept": "application/json",
                    "origin": ACCOUNTS_URL,
                    "referer": f"{ACCOUNTS_URL}/sign-up",
                    "x-requested-with": "XMLHttpRequest"
                },
                data=json_data,
                timeout=30
            )
            
            print(f"    HTTP状态: {response.status_code}")
            print(f"    响应大小: {len(response.content)} bytes")
            
            if response.status_code == 200:
                # 分析响应内容
                try:
                    json_response = response.json()
                    print(f"    📊 JSON响应: {json_response}")
                    
                    # 检查成功标志
                    success_indicators = [
                        json_response.get('success'),
                        json_response.get('status') == 'success',
                        json_response.get('message'),
                        'sent' in str(json_response).lower(),
                        'email' in str(json_response).lower()
                    ]
                    
                    if any(success_indicators):
                        print(f"    ✅ 邮件发送成功!")
                        
                        # 检查是否有发送时间信息
                        if 'time' in str(json_response).lower():
                            print(f"    ⏰ 包含时间信息")
                        
                        # 检查是否有邮件ID
                        if 'id' in str(json_response).lower() or 'uuid' in str(json_response).lower():
                            print(f"    🆔 包含邮件ID")
                        
                        return True, email
                    else:
                        print(f"    ⚠️ 响应未明确表示成功")
                        
                except json.JSONDecodeError:
                    # HTML响应分析
                    content = response.content.decode('utf-8', errors='ignore')
                    
                    # 查找成功关键词
                    success_keywords = [
                        'email sent',
                        'check your email',
                        'verification sent',
                        'code sent',
                        'confirmation sent',
                        'please check',
                        'inbox',
                        'spam'
                    ]
                    
                    found_keywords = [kw for kw in success_keywords if kw in content.lower()]
                    
                    if found_keywords:
                        print(f"    ✅ HTML响应包含成功关键词: {found_keywords}")
                        return True, email
                    else:
                        print(f"    ⚠️ HTML响应未包含成功关键词")
                        print(f"    📄 内容预览: {content[:300]}...")
            
            elif response.status_code == 429:
                print(f"    ⏰ 请求过于频繁，等待...")
                time.sleep(random.uniform(2, 5))
                continue
                
            elif response.status_code == 403:
                print(f"    ❌ 403拦截")
                continue
                
            else:
                print(f"    ⚠️ HTTP {response.status_code}")
                
        except Exception as e:
            print(f"    ❌ 请求异常: {e}")
            continue
        
        # 添加延迟避免被限制
        time.sleep(random.uniform(1, 2))
    
    print(f"\n❌ 所有邮箱测试都失败")
    return False, None

def check_email_service_status():
    """检查常用邮箱服务状态"""
    print("\n🔍 检查邮箱服务状态")
    print("=" * 60)
    
    # 检查临时邮箱服务
    temp_email_services = [
        ("10minutemail", "https://10minutemail.com"),
        ("guerrillamail", "http://api.guerrillamail.com/ajax.php?f=get_email_address"),
        ("tempmail", "https://tempmail.org"),
        ("temp-mail", "https://temp-mail.org")
    ]
    
    for service_name, service_url in temp_email_services:
        print(f"\n  📧 检查服务: {service_name}")
        
        try:
            session = cffi_requests.Session(impersonate="chrome131", timeout=10)
            response = session.get(service_url, timeout=10)
            
            print(f"    状态: {response.status_code}")
            
            if response.status_code == 200:
                print(f"    ✅ {service_name} 服务可用")
                
                # 尝试获取临时邮箱
                if "guerrillamail" in service_name:
                    try:
                        data = response.json()
                        email = data.get('email_addr', '')
                        if email:
                            print(f"    📧 获取到临时邮箱: {email}")
                    except:
                        pass
            else:
                print(f"    ❌ {service_name} 服务不可用")
                
        except Exception as e:
            print(f"    ❌ {service_name} 检查失败: {e}")

def main():
    success, working_email = test_email_delivery()
    
    if not success:
        check_email_service_status()
    
    print("\n" + "=" * 60)
    if success:
        print(f"🎯 结论: 邮件发送功能正常")
        print(f"✅ 使用邮箱: {working_email}")
        print("💡 建议:")
        print("  - OTP发送成功，问题可能在邮箱服务")
        print("  - 尝试使用更可靠的邮箱服务")
        print("  - 检查垃圾邮件文件夹")
        print("  - 增加等待时间")
    else:
        print("🎯 结论: 邮件发送功能异常")
        print("❌ 可能的原因:")
        print("  - API端点问题")
        print("  - 请求格式不正确")
        print("  - 服务器限制")
        print("  - 需要额外的认证参数")
    
    return success

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
