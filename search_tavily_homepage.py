#!/usr/bin/env python3
"""
搜索Tavily主页中的注册相关信息
"""
import re

# 读取主页内容
with open("tavily_homepage.html", "r", encoding="utf-8") as f:
    content = f.read()

# 搜索注册相关的关键词
patterns = [
    r'sign.*?up',
    r'register',
    r'login',
    r'auth',
    r'create.*?account',
    r'get.*?started',
    r'join',
]

print("🔍 搜索Tavily主页中的注册相关信息...")
print("=" * 60)

found_items = []
for pattern in patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ 找到 '{pattern}': {len(matches)} 个匹配")
        for match in list(set(matches))[:5]:  # 只显示前5个不重复的匹配
            # 找到匹配位置的上下文
            index = content.lower().find(match.lower())
            if index != -1:
                start = max(0, index - 50)
                end = min(len(content), index + len(match) + 50)
                context = content[start:end]
                print(f"    上下文: ...{context}...")
        found_items.extend(matches)

print(f"\n📊 总共找到 {len(found_items)} 个相关项")

# 搜索按钮和链接
button_patterns = [
    r'<button[^>]*>(.*?)</button>',
    r'<a[^>]*>(.*?)</a>',
    r'onclick=["\']([^"\']*)["\']',
    r'href=["\']([^"\']*)["\']',
]

print(f"\n🔍 搜索按钮和链接...")
for pattern in button_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    relevant_matches = []
    for match in matches:
        if any(keyword in match.lower() for keyword in ['sign', 'register', 'login', 'auth', 'join', 'start']):
            relevant_matches.append(match)
    
    if relevant_matches:
        print(f"✅ {pattern}: {len(relevant_matches)} 个相关匹配")
        for match in relevant_matches[:3]:
            print(f"    {match}")

# 搜索JavaScript中的注册逻辑
js_patterns = [
    r'window\.location\s*=\s*["\']([^"\']+)["\']',
    r'fetch\(["\']([^"\']+)["\']',
    r'router\.push\(["\']([^"\']+)["\']',
    r'navigate\(["\']([^"\']+)["\']',
]

print(f"\n🔍 搜索JavaScript导航...")
for pattern in js_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    relevant_matches = []
    for match in matches:
        if any(keyword in match.lower() for keyword in ['sign', 'register', 'login', 'auth', 'join']):
            relevant_matches.append(match)
    
    if relevant_matches:
        print(f"✅ {pattern}: {len(relevant_matches)} 个相关匹配")
        for match in relevant_matches[:3]:
            print(f"    {match}")

if not found_items:
    print("\n❌ 未找到任何注册相关信息")
    print("💡 这可能意味着:")
    print("   1. Tavily已暂停新用户注册")
    print("   2. 只接受邀请注册")
    print("   3. 使用第三方OAuth注册")
    print("   4. 注册功能隐藏在JavaScript中")
