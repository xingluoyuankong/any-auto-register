#!/usr/bin/env python3
"""
调试Cloudflare响应内容
分析具体被阻止的原因
"""
import os
import sys
import time
import json
import random
from typing import Optional

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False
    import requests


class CloudflareDebugger:
    """Cloudflare响应调试器"""
    
    ACCOUNTS_URL = "https://accounts.x.ai"
    
    def __init__(self, log_fn=print):
        self.log = log_fn
        self.session = None
        
    def debug_cloudflare_response(self):
        """调试Cloudflare响应"""
        if not CURL_CFFI_AVAILABLE:
            self.log("❌ curl_cffi 不可用")
            return
        
        # 尝试不同的浏览器指纹
        fingerprints = [
            BrowserType.chrome131,
            BrowserType.chrome133a,
            BrowserType.chrome136,
            BrowserType.chrome120,
            BrowserType.chrome110,
            BrowserType.chrome107,
            BrowserType.chrome104,
            BrowserType.chrome99,
        ]
        
        for fp in fingerprints:
            self.log(f"\n🔄 测试浏览器指纹: {fp}")
            
            try:
                # 创建session
                session = cffi_requests.Session(impersonate=fp)
                session.verify = False
                
                # 设置headers
                session.headers.update({
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
                    "Accept-Encoding": "gzip, deflate, br",
                    "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"Windows"',
                    "DNT": "1",
                    "Connection": "keep-alive",
                    "Upgrade-Insecure-Requests": "1",
                })
                
                # 访问首页
                response = session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
                self.log(f"  首页状态: {response.status_code}")
                
                # 检查响应内容
                content = response.text
                if "cloudflare" in content.lower():
                    self.log("  ❌ 检测到Cloudflare页面")
                    
                    # 提取关键信息
                    if "ray id" in content.lower():
                        import re
                        ray_id = re.search(r'ray id[:\s]*([a-f0-9]+)', content.lower())
                        if ray_id:
                            self.log(f"  📍 Cloudflare Ray ID: {ray_id.group(1)}")
                    
                    if "challenge" in content.lower():
                        self.log("  📍 触发了Challenge验证")
                    
                    if "captcha" in content.lower():
                        self.log("  📍 触发了CAPTCHA验证")
                    
                    # 显示部分内容用于调试
                    self.log(f"  📄 响应内容片段: {content[:200]}...")
                    
                else:
                    self.log("  ✅ 没有检测到Cloudflare阻止")
                    self.log(f"  📄 响应内容片段: {content[:200]}...")
                    
                    # 尝试访问注册页面
                    signup_response = session.get(f"{self.ACCOUNTS_URL}/sign-up", timeout=15)
                    self.log(f"  注册页面状态: {signup_response.status_code}")
                    
                    if "cloudflare" not in signup_response.text.lower():
                        self.log("  ✅ 注册页面也绕过了Cloudflare!")
                        return True
                
                time.sleep(1)
                
            except Exception as e:
                self.log(f"  ❌ 异常: {e}")
        
        return False
    
    def test_with_different_headers(self):
        """测试不同的headers组合"""
        if not CURL_CFFI_AVAILABLE:
            self.log("❌ curl_cffi 不可用")
            return
        
        self.log("\n🔄 测试不同的headers组合")
        
        # 基础session
        session = cffi_requests.Session(impersonate=BrowserType.chrome131)
        session.verify = False
        
        # 不同的headers组合
        headers_combinations = [
            {
                "name": "最小headers",
                "headers": {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                }
            },
            {
                "name": "标准浏览器headers",
                "headers": {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept-Encoding": "gzip, deflate, br",
                }
            },
            {
                "name": "完整浏览器headers",
                "headers": {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
                    "Accept-Encoding": "gzip, deflate, br, zstd",
                    "sec-ch-ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
                    "sec-ch-ua-mobile": "?0",
                    "sec-ch-ua-platform": '"Windows"',
                    "sec-ch-ua-arch": '"x86"',
                    "sec-ch-ua-bitness": '"64"',
                    "sec-fetch-dest": "document",
                    "sec-fetch-mode": "navigate",
                    "sec-fetch-site": "none",
                    "sec-fetch-user": "?1",
                    "upgrade-insecure-requests": "1",
                }
            }
        ]
        
        for combo in headers_combinations:
            self.log(f"\n🔄 测试: {combo['name']}")
            
            try:
                session.headers.clear()
                session.headers.update(combo['headers'])
                
                response = session.get(f"{self.ACCOUNTS_URL}/", timeout=15)
                self.log(f"  状态: {response.status_code}")
                
                if "cloudflare" in response.text.lower():
                    self.log("  ❌ 仍然被Cloudflare阻止")
                else:
                    self.log("  ✅ 成功绕过Cloudflare!")
                    return True
                
            except Exception as e:
                self.log(f"  ❌ 异常: {e}")
        
        return False
    
    def analyze_tls_fingerprint(self):
        """分析TLS指纹"""
        if not CURL_CFFI_AVAILABLE:
            self.log("❌ curl_cffi 不可用")
            return
        
        self.log("\n🔄 分析TLS指纹")
        
        # 使用JA3指纹检查工具
        try:
            session = cffi_requests.Session(impersonate=BrowserType.chrome131)
            session.verify = False
            
            # 访问一个返回TLS信息的网站
            response = session.get("https://tls.peet.ws/api/all", timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                self.log(f"  TLS版本: {data.get('tls_version', 'Unknown')}")
                self.log(f"  密码套件: {data.get('cipher_suite', 'Unknown')}")
                self.log(f"  JA3指纹: {data.get('ja3_hash', 'Unknown')}")
            else:
                self.log(f"  TLS检查失败: {response.status_code}")
                
        except Exception as e:
            self.log(f"  TLS分析异常: {e}")


def main():
    """主函数"""
    print("🎯 Cloudflare响应调试器")
    print("=" * 50)
    
    debugger = CloudflareDebugger()
    
    # 调试不同的浏览器指纹
    success = debugger.debug_cloudflare_response()
    
    if not success:
        # 测试不同的headers
        debugger.test_with_different_headers()
    
    # 分析TLS指纹
    debugger.analyze_tls_fingerprint()
    
    print("\n✅ 调试完成")


if __name__ == "__main__":
    main()
