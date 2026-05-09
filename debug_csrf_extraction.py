#!/usr/bin/env python3
"""
调试CSRF Token提取失败问题
精确定位为什么无法提取到CSRF Token
"""
import re
import json
from curl_cffi import requests as cffi_requests

ACCOUNTS_URL = "https://accounts.x.ai"

def debug_csrf_extraction():
    print("🔍 调试CSRF Token提取失败问题")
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
    print("\n📄 步骤1: 获取注册页面")
    try:
        response = session.get(f'{ACCOUNTS_URL}/sign-up', timeout=15)
        content = response.content.decode('utf-8', errors='ignore')
        
        print(f"  页面状态: {response.status_code}")
        print(f"  页面大小: {len(content)} bytes")
        print(f"  响应头数量: {len(response.headers)}")
        
        # 检查关键响应头
        key_headers = ['x-nonce', 'x-csrf-token', 'set-cookie', 'content-security-policy']
        for header in key_headers:
            if header in response.headers:
                value = response.headers[header]
                print(f"  📋 {header}: {value[:100]}...")
        
        # 检查cookies
        print(f"  🍪 Cookies数量: {len(session.cookies)}")
        for cookie in session.cookies:
            if 'csrf' in cookie.name.lower() or 'nonce' in cookie.name.lower():
                print(f"    🍪 {cookie.name}: {cookie.value[:50]}...")
        
    except Exception as e:
        print(f"  ❌ 获取页面失败: {e}")
        return False
    
    # 2. 深度搜索CSRF相关内容
    print("\n🔍 步骤2: 深度搜索CSRF相关内容")
    
    # 搜索所有可能的CSRF模式
    csrf_patterns = [
        # 标准CSRF模式
        r'csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'_csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'csrfToken["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'csrf_token["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        
        # JSON格式
        r'"csrf":"([^"]+)"',
        r'"csrfToken":"([^"]+)"',
        r'"csrf_token":"([^"]+)"',
        r'"_csrf":"([^"]+)"',
        
        # HTML表单
        r'name=["\']csrf["\'][^>]*value=["\']([^"\']+)["\']',
        r'name=["\']_csrf["\'][^>]*value=["\']([^"\']+)["\']',
        r'name=["\']csrfToken["\'][^>]*value=["\']([^"\']+)["\']',
        
        # 隐藏字段
        r'type=["\']hidden["\'][^>]*name=["\']csrf["\'][^>]*value=["\']([^"\']+)["\']',
        r'type=["\']hidden["\'][^>]*name=["\']_csrf["\'][^>]*value=["\']([^"\']+)["\']',
        
        # Next.js特定
        r'__NEXT_DATA__.*?csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'__NEXT_DATA__.*?_csrf["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        
        # Meta标签
        r'name=["\']csrf-token["\'][^>]*content=["\']([^"\']+)["\']',
        r'name=["\']_csrf["\'][^>]*content=["\']([^"\']+)["\']',
        
        # JavaScript变量
        r'var\s+csrf\s*=\s*["\']([^"\']+)["\']',
        r'let\s+csrf\s*=\s*["\']([^"\']+)["\']',
        r'const\s+csrf\s*=\s*["\']([^"\']+)["\']',
        r'window\.csrf\s*=\s*["\']([^"\']+)["\']',
        
        # 可能的变体
        r'token["\']?\s*[:=]\s*["\']([a-f0-9-]{36})["\']',  # UUID格式
        r'token["\']?\s*[:=]\s*["\']([A-Za-z0-9+/]{20,}={0,2})["\']',  # Base64格式
    ]
    
    found_csrf = set()
    for i, pattern in enumerate(csrf_patterns):
        try:
            matches = re.findall(pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
            if matches:
                print(f"  ✅ 模式 {i+1}: 找到 {len(matches)} 个匹配")
                for match in matches[:3]:  # 只显示前3个
                    print(f"    📍 {match}")
                    found_csrf.add(match)
            else:
                print(f"  ❌ 模式 {i+1}: 无匹配")
        except Exception as e:
            print(f"  ❌ 模式 {i+1}: 错误 {e}")
    
    # 3. 搜索Nonce相关内容
    print("\n🔐 步骤3: 搜索Nonce相关内容")
    
    nonce_patterns = [
        r'nonce["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'_nonce["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'"nonce":"([^"]+)"',
        r'name=["\']nonce["\'][^>]*value=["\']([^"\']+)["\']',
        r'name=["\']_nonce["\'][^>]*value=["\']([^"\']+)["\']',
        r'var\s+nonce\s*=\s*["\']([^"\']+)["\']',
        r'window\.nonce\s*=\s*["\']([^"\']+)["\']',
    ]
    
    found_nonce = set()
    for i, pattern in enumerate(nonce_patterns):
        try:
            matches = re.findall(pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
            if matches:
                print(f"  ✅ Nonce模式 {i+1}: 找到 {len(matches)} 个匹配")
                for match in matches[:3]:
                    print(f"    📍 {match}")
                    found_nonce.add(match)
            else:
                print(f"  ❌ Nonce模式 {i+1}: 无匹配")
        except Exception as e:
            print(f"  ❌ Nonce模式 {i+1}: 错误 {e}")
    
    # 4. 搜索可能的Token存储位置
    print("\n📍 步骤4: 搜索可能的Token存储位置")
    
    # 搜索script标签中的内容
    script_pattern = r'<script[^>]*>(.*?)</script>'
    scripts = re.findall(script_pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
    
    print(f"  📄 找到 {len(scripts)} 个script标签")
    
    token_in_scripts = set()
    for i, script in enumerate(scripts[:5]):  # 只分析前5个
        if len(script) > 100:  # 跳过太短的
            # 在script中搜索token
            for pattern in csrf_patterns[:5]:  # 使用前几个模式
                try:
                    matches = re.findall(pattern, script, re.IGNORECASE)
                    if matches:
                        print(f"    📍 Script {i+1}: 找到token {matches[0][:50]}...")
                        token_in_scripts.update(matches)
                except:
                    pass
    
    # 5. 搜索JSON数据
    print("\n📊 步骤5: 搜索JSON数据")
    
    # 查找JSON对象
    json_pattern = r'\{[^{}]*["\'](?:csrf|token|nonce)["\'][^{}]*\}'
    json_objects = re.findall(json_pattern, content, re.IGNORECASE | re.MULTILINE | re.DOTALL)
    
    print(f"  📊 找到 {len(json_objects)} 个可能的JSON对象")
    
    for i, json_obj in enumerate(json_objects[:3]):
        print(f"    📊 JSON {i+1}: {json_obj[:100]}...")
    
    # 6. 检查页面结构
    print("\n🏗️ 步骤6: 检查页面结构")
    
    # 检查是否是单页应用
    spa_indicators = ['__NEXT_DATA__', 'react', 'vue', 'angular', 'webpack']
    for indicator in spa_indicators:
        if indicator in content:
            print(f"  ✅ 发现 {indicator} - 可能是单页应用")
    
    # 检查是否有动态加载
    dynamic_indicators = ['fetch(', 'axios.', 'XMLHttpRequest', 'WebSocket']
    for indicator in dynamic_indicators:
        if indicator in content:
            print(f"  ✅ 发现 {indicator} - 可能有动态加载")
    
    # 7. 总结
    print("\n🎯 总结:")
    print(f"  找到CSRF Token: {len(found_csrf)} 个")
    print(f"  找到Nonce: {len(found_nonce)} 个")
    print(f"  Script中的Token: {len(token_in_scripts)} 个")
    
    if found_csrf:
        print("  ✅ CSRF Token示例:")
        for token in list(found_csrf)[:3]:
            print(f"    📍 {token}")
    
    if found_nonce:
        print("  ✅ Nonce示例:")
        for nonce in list(found_nonce)[:3]:
            print(f"    📍 {nonce}")
    
    if not found_csrf and not found_nonce:
        print("  ❌ 未找到CSRF保护信息")
        print("  💡 可能的原因:")
        print("    - CSRF Token通过JavaScript动态生成")
        print("    - 需要执行JavaScript才能获取")
        print("    - Token在其他请求中返回")
        print("    - 使用了不同的保护机制")
    
    return len(found_csrf) > 0 or len(found_nonce) > 0

def main():
    success = debug_csrf_extraction()
    
    print("\n" + "=" * 60)
    if success:
        print("🎯 找到CSRF信息，需要修复提取逻辑")
    else:
        print("🎯 未找到CSRF信息，需要其他方法")
        print("💡 建议尝试:")
        print("  1. 使用Selenium执行JavaScript")
        print("  2. 分析网络请求找到真实端点")
        print("  3. 检查是否需要其他认证方式")

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
