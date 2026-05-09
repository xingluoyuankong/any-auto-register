#!/usr/bin/env python3
"""测试代理可用性 - 验证 Kookeey 代理是否可用于 AWS Kiro 注册"""
import time
import json
import requests
from urllib.parse import urlparse

# 代理配置 - 新提供的代理
PROXY_HOST = "gate-jp.kookeey.info"
PROXY_PORT = 1000
PROXY_USER = "7896618-c94a0f9d"
PROXY_PASS = "96871744-JP-50487677"

# 尝试两种代理格式
PROXY_URLS = [
    f"http://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}",
    f"socks5://{PROXY_USER}:{PROXY_PASS}@{PROXY_HOST}:{PROXY_PORT}",
]

TIMEOUT = 60  # 增加超时到 60 秒
WORKING_PROXY = None

def test_proxy_connectivity():
    """测试代理基本连通性"""
    print("=" * 60)
    print("1. 测试代理基本连通性...")
    
    for proxy_url in PROXY_URLS:
        proxy_display = proxy_url.replace(PROXY_PASS, '***')
        print(f"\n   尝试: {proxy_display}")
        
        try:
            # 测试 1: 获取出口 IP
            r = requests.get(
                "https://httpbin.org/ip",
                proxies={"http": proxy_url, "https": proxy_url},
                timeout=TIMEOUT
            )
            if r.status_code == 200:
                data = r.json()
                print(f"   ✅ 代理连接成功")
                print(f"   📍 出口 IP: {data.get('origin', 'unknown')}")
                global WORKING_PROXY
                WORKING_PROXY = proxy_url
                return True, proxy_url
            else:
                print(f"   ❌ 代理测试失败: HTTP {r.status_code}")
        except Exception as e:
            print(f"   ❌ 代理连接失败: {e}")
    
    return False, None

def test_ip_location(proxy_url):
    """测试 IP 地理位置"""
    print("\n" + "=" * 60)
    print("2. 测试 IP 地理位置...")
    
    try:
        # 使用 ip-api 获取地理位置
        r = requests.get(
            "http://ip-api.com/json/",
            proxies={"http": proxy_url, "https": proxy_url},
            timeout=TIMEOUT
        )
        
        if r.status_code == 200:
            data = r.json()
            print(f"   📍 国家: {data.get('country', 'unknown')}")
            print(f"   📍 地区: {data.get('regionName', 'unknown')}")
            print(f"   📍 城市: {data.get('city', 'unknown')}")
            print(f"   📍 ISP: {data.get('isp', 'unknown')}")
            
            if data.get('country') == 'Japan':
                print("   ✅ IP 位于日本（符合住宅代理预期）")
                return True
            else:
                print(f"   ⚠️ IP 不在日本，实际位于: {data.get('country')}")
                return False
        else:
            print(f"   ⚠️ 无法获取 IP 信息: HTTP {r.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ IP 检测失败: {e}")
        return False

def test_aws_accessibility(proxy_url):
    """测试通过代理访问 AWS 登录页面"""
    print("\n" + "=" * 60)
    print("3. 测试 AWS 访问性...")
    
    try:
        # 测试 AWS signin 页面
        r = requests.get(
            "https://us-east-1.signin.aws/platform/d-9067642ac7/login",
            proxies={"http": proxy_url, "https": proxy_url},
            timeout=TIMEOUT,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            allow_redirects=True
        )
        
        print(f"   AWS signin 状态: {r.status_code}")
        
        if r.status_code == 200:
            print("   ✅ 可访问 AWS 登录页面")
            # 检查是否包含 workflowStateHandle（注册流程需要的）
            if "workflowStateHandle" in r.text:
                print("   ✅ 页面包含 workflowStateHandle（可用于注册流程）")
            return True
        else:
            print(f"   ⚠️ AWS 返回非 200 状态: {r.status_code}")
            print(f"   响应: {r.text[:200]}")
            return False
            
    except Exception as e:
        print(f"   ❌ AWS 访问失败: {e}")
        return False

def test_kiro_accessibility(proxy_url):
    """测试通过代理访问 Kiro 登录页面"""
    print("\n" + "=" * 60)
    print("4. 测试 Kiro 访问性...")
    
    try:
        r = requests.get(
            "https://app.kiro.dev/",
            proxies={"http": proxy_url, "https": proxy_url},
            timeout=TIMEOUT,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
        )
        
        print(f"   Kiro app 状态: {r.status_code}")
        
        if r.status_code == 200:
            print("   ✅ 可访问 Kiro 应用")
            return True
        else:
            print(f"   ⚠️ Kiro 返回非 200 状态: {r.status_code}")
            return False
            
    except Exception as e:
        print(f"   ❌ Kiro 访问失败: {e}")
        return False

def main():
    print("=" * 60)
    print("代理可用性测试 - Kookeey 日本住宅代理")
    print(f"代理: {PROXY_HOST}:{PROXY_PORT}")
    print("=" * 60)
    
    # 测试 1: 基本连通性
    connected, proxy_url = test_proxy_connectivity()
    if not connected:
        print("\n" + "=" * 60)
        print("❌ 代理连接失败，无法继续测试")
        print("=" * 60)
        return False
    
    results = []
    results.append(("IP 地理位置", test_ip_location(proxy_url)))
    results.append(("AWS 访问", test_aws_accessibility(proxy_url)))
    results.append(("Kiro 访问", test_kiro_accessibility(proxy_url)))
    
    # 总结
    print("\n" + "=" * 60)
    print("测试结果总结:")
    print("=" * 60)
    print(f"   代理连通性: ✅ 通过")
    
    all_passed = True
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 失败"
        print(f"   {name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("🎉 代理测试全部通过！可以用于 Kiro 注册")
        print(f"\n可用代理地址: {proxy_url.replace(PROXY_PASS, '***')}")
    else:
        print("⚠️ 部分测试未通过，但代理可用")
    print("=" * 60)
    
    return True

if __name__ == "__main__":
    main()
