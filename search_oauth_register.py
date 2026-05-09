#!/usr/bin/env python3
"""
搜索Microsoft OAuth页面中的注册选项
找到具体的注册入口
"""
import re

# 读取OAuth页面内容
with open("tavily_microsoft_oauth.html", "r", encoding="utf-8") as f:
    content = f.read()

print("🔍 搜索Microsoft OAuth页面中的注册选项")
print("=" * 60)

# 搜索所有包含"register"的内容
register_patterns = [
    r'register',
    r'create.*?account',
    r'sign.*?up',
    r'new.*?user',
    r'get.*?started',
]

found_items = []
for pattern in register_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ 找到 '{pattern}': {len(matches)} 个匹配")
        for match in list(set(matches))[:3]:  # 只显示前3个不重复的匹配
            # 找到匹配位置的上下文
            index = content.lower().find(match.lower())
            if index != -1:
                start = max(0, index - 100)
                end = min(len(content), index + len(match) + 100)
                context = content[start:end]
                print(f"    上下文: ...{context}...")
        found_items.extend(matches)

# 搜索JavaScript中的注册相关函数和变量
js_patterns = [
    r'function\s+(\w*[Rr]egister\w*)',
    r'var\s+(\w*[Rr]egister\w*)',
    r'id\s*=\s*["\']([^"\']*register[^"\']*)["\']',
    r'class\s*=\s*["\']([^"\']*register[^"\']*)["\']',
    r'data-[^=]*\s*=\s*["\']([^"\']*register[^"\']*)["\']',
]

print(f"\n🔍 搜索JavaScript中的注册相关元素...")
for pattern in js_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ {pattern}: {len(matches)} 个匹配")
        for match in set(matches)[:3]:
            print(f"    {match}")

# 搜索URL和链接
url_patterns = [
    r'href\s*=\s*["\']([^"\']*register[^"\']*)["\']',
    r'action\s*=\s*["\']([^"\']*register[^"\']*)["\']',
    r'url["\']?\s*:\s*["\']([^"\']*register[^"\']*)["\']',
]

print(f"\n🔍 搜索注册相关的URL...")
for pattern in url_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ {pattern}: {len(matches)} 个匹配")
        for match in set(matches):
            print(f"    {match}")

# 搜索配置中的字符串
config_patterns = [
    r'"([^"]*register[^"]*)"',
    r'"([^"]*signup[^"]*)"',
    r'"([^"]*create[^"]*)"',
]

print(f"\n🔍 搜索配置字符串...")
for pattern in config_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ {pattern}: {len(matches)} 个匹配")
        for match in list(set(matches))[:5]:
            print(f"    {match}")

print(f"\n📊 总共找到 {len(found_items)} 个注册相关项")

# 搜索特定的Microsoft注册流程
print(f"\n🔍 搜索Microsoft特定的注册流程...")
microsoft_patterns = [
    r'CreateAccount',
    r'UserFlow',
    r'SignUp',
    r'account\.live\.com',
    r'live\.com',
    r'outlook\.com',
]

for pattern in microsoft_patterns:
    if pattern in content:
        print(f"✅ 找到Microsoft相关: {pattern}")

# 检查是否包含创建新账户的链接
print(f"\n🔍 检查创建新账户的链接...")
create_account_patterns = [
    r'["\']([^"\']*create[^"\']*account[^"\']*)["\']',
    r'["\']([^"\']*get[^"\']*account[^"\']*)["\']',
    r'["\']([^"\']*new[^"\']*account[^"\']*)["\']',
]

for pattern in create_account_patterns:
    matches = re.findall(pattern, content, re.IGNORECASE)
    if matches:
        print(f"✅ {pattern}: {matches}")

if not found_items:
    print("\n⚠️ 页面中可能没有明显的注册选项")
    print("💡 这可能意味着:")
    print("   1. 注册选项通过JavaScript动态加载")
    print("   2. 需要特定的用户代理或参数")
    print("   3. 注册流程在不同的页面")
    print("   4. 需要先点击某个按钮才能显示注册选项")

print("\n🎯 下一步建议:")
print("1. 尝试访问Microsoft账户创建页面")
print("2. 模拟浏览器行为，等待JavaScript加载")
print("3. 检查是否有隐藏的注册元素")
print("4. 尝试不同的OAuth参数")
