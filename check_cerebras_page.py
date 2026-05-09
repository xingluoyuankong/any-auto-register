#!/usr/bin/env python3
"""检查 Cerebras 页面上的 Stytch 配置"""
from curl_cffi import requests
import re

url = "https://cloud.cerebras.ai"
resp = requests.get(url, impersonate="chrome124", timeout=30)

print(f"Status: {resp.status_code}")
print(f"Content length: {len(resp.text)}")

# 如果内容太少，可能是被拦截
if len(resp.text) < 1000:
    print(f"Response: {resp.text[:500]}")
    exit(1)

# 搜索 stytch 相关内容
patterns = [
    (r"public-token-\w+", "Public Token"),
    (r"stytch[^\"'<>]*", "Stytch refs"),
    (r"x-sdk-client[^\"'<>]*", "SDK Client"),
    (r"sdk[^\"]*version[^\"]*", "SDK Version"),
    (r"stytch-sdk[^\"'<>]*", "Stytch SDK ref"),
]

for pattern, name in patterns:
    matches = re.findall(pattern, resp.text, re.IGNORECASE)
    if matches:
        print(f"\n{name}:")
        for m in sorted(set(matches))[:10]:
            print(f"  {m}")

# 查找 JS 文件中的 stytch 配置
print("\n\n查找 JS 文件...")
js_files = re.findall(r'[^"\']*\.(?:js|mjs)[^"\'<>]*', resp.text)
stytch_js = [f for f in js_files if 'stytch' in f.lower()]
if stytch_js:
    print("Stytch JS files:")
    for f in stytch_js[:5]:
        print(f"  {f}")
