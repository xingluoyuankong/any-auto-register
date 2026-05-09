#!/usr/bin/env python3
"""从 Cerebras 页面获取 Stytch public token"""
from curl_cffi import requests
import re

url = "https://cloud.cerebras.ai"
resp = requests.get(url, impersonate="chrome124", timeout=30)

print(f"Status: {resp.status_code}")
print(f"Content length: {len(resp.text)}\n")

# 搜索 public token
pattern = r'public-token-[a-f0-9-]+'
tokens = re.findall(pattern, resp.text)

if tokens:
    unique_tokens = list(set(tokens))
    print(f"找到 {len(unique_tokens)} 个 unique public token(s):")
    for i, token in enumerate(unique_tokens, 1):
        print(f"  {i}. {token}")
    
    # 检查是否与代码中的 token 不同
    old_token = "public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e"
    if old_token in unique_tokens:
        print("\n✅ Token 仍然是有效的")
    else:
        print(f"\n⚠️  代码中的 token 不在页面中！")
        print(f"   代码: {old_token}")
        print(f"   页面找到: {unique_tokens[0] if unique_tokens else 'None'}")
else:
    print("未找到 public token")
    
    # 搜索任何 stytch 相关内容
    stytch_refs = re.findall(r'stytch[^"\'<>\s]*', resp.text, re.IGNORECASE)
    if stytch_refs:
        print(f"\n找到 {len(set(stytch_refs))} 个 stytch 引用:")
        for ref in sorted(set(stytch_refs))[:20]:
            print(f"  {ref}")
