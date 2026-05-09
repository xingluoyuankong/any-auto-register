#!/usr/bin/env python3
"""检查 Stytch SDK 版本"""
from curl_cffi import requests

try:
    npm_resp = requests.get("https://registry.npmjs.org/@stytch/vanilla-js", impersonate="chrome124", timeout=10)
    if npm_resp.status_code == 200:
        data = npm_resp.json()
        latest = data.get("dist-tags", {}).get("latest", "unknown")
        print(f"Stytch @stytch/vanilla-js latest: {latest}")
        
        # 获取版本详情
        versions = list(data.get("versions", {}).keys())[-5:]
        print(f"Recent versions: {versions}")
except Exception as e:
    print(f"npm check failed: {e}")

# 也试试 stytch 包
try:
    npm_resp2 = requests.get("https://registry.npmjs.org/stytch", impersonate="chrome124", timeout=10)
    if npm_resp2.status_code == 200:
        data2 = npm_resp2.json()
        latest2 = data2.get("dist-tags", {}).get("latest", "unknown")
        print(f"\nStytch 'stytch' package latest: {latest2}")
except Exception as e:
    print(f"npm check 2 failed: {e}")

# 检查 @stytch/stytch-js
try:
    npm_resp3 = requests.get("https://registry.npmjs.org/@stytch/stytch-js", impersonate="chrome124", timeout=10)
    if npm_resp3.status_code == 200:
        data3 = npm_resp3.json()
        latest3 = data3.get("dist-tags", {}).get("latest", "unknown")
        print(f"Stytch @stytch/stytch-js latest: {latest3}")
except Exception as e:
    print(f"npm check 3 failed: {e}")
