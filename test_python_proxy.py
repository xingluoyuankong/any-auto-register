#!/usr/bin/env python3
"""测试 Python 代理连通性 - 对比 curl_cffi 和 requests"""
import os
import sys

# 显示环境变量
print("=" * 60)
print("环境变量检查:")
print(f"  HTTP_PROXY: {os.environ.get('HTTP_PROXY', 'not set')}")
print(f"  HTTPS_PROXY: {os.environ.get('HTTPS_PROXY', 'not set')}")
print(f"  NO_PROXY: {os.environ.get('NO_PROXY', 'not set')}")
print(f"  http_proxy: {os.environ.get('http_proxy', 'not set')}")
print(f"  https_proxy: {os.environ.get('https_proxy', 'not set')}")

# 清理可能干扰的环境变量
for key in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
    if key in os.environ:
        del os.environ[key]
        print(f"  已清理: {key}")

PROXY = "http://7896618-c94a0f9d:96871744-JP-50487677@gate-jp.kookeey.info:1000"
PROXY_DISPLAY = PROXY.replace("96871744-JP-50487677", "***")

print("\n" + "=" * 60)
print("测试 1: 使用标准 requests 库")
print(f"  代理: {PROXY_DISPLAY}")

try:
    import requests
    r = requests.get(
        "https://httpbin.org/ip",
        proxies={"http": PROXY, "https": PROXY},
        timeout=30
    )
    print(f"  ✅ 成功! 状态: {r.status_code}")
    print(f"  响应: {r.text}")
except Exception as e:
    print(f"  ❌ 失败: {e}")

print("\n" + "=" * 60)
print("测试 2: 使用 curl_cffi (和 Kiro 注册相同)")
print(f"  代理: {PROXY_DISPLAY}")

try:
    import curl_requests
    s = curl_requests.Session(impersonate="chrome131")
    s.proxies = {"http": PROXY, "https": PROXY}
    
    r = s.get(
        "https://httpbin.org/ip",
        timeout=30
    )
    print(f"  ✅ 成功! 状态: {r.status_code}")
    print(f"  响应: {r.text}")
except Exception as e:
    print(f"  ❌ 失败: {e}")

print("\n" + "=" * 60)
print("测试 3: DNS 解析")
import socket
try:
    ip = socket.gethostbyname("gate-jp.kookeey.info")
    print(f"  gate-jp.kookeey.info -> {ip}")
except Exception as e:
    print(f"  ❌ DNS 解析失败: {e}")

print("\n" + "=" * 60)
