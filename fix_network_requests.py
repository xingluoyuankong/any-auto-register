#!/usr/bin/env python3
"""
修复网络请求问题
添加真实的浏览器headers和参数
"""
import requests
import json


def test_with_real_browser_headers():
    """使用真实浏览器headers测试"""
    print("🔧 使用真实浏览器headers测试")
    print("=" * 60)
    
    # 真实浏览器headers
    real_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Cache-Control": "max-age=0",
    }
    
    platforms = {
        "cerebras": "https://cloud.cerebras.ai",
        "tavily": "https://app.tavily.com", 
        "grok": "https://grok.x.ai",
        "chatgpt": "https://chat.openai.com",
        "cursor": "https://cursor.sh",
        "windsurf": "https://windsurf.ai"
    }
    
    results = {}
    
    for platform, url in platforms.items():
        print(f"\n🔄 测试 {platform}: {url}")
        
        try:
            # 使用真实headers
            session = requests.Session()
            session.headers.update(real_headers)
            
            r = session.get(url, timeout=15)
            
            print(f"  状态: {r.status_code}")
            print(f"  内容长度: {len(r.text)}")
            
            # 检查是否成功
            if r.status_code == 200:
                content = r.text.lower()
                
                # 查找注册相关内容
                signup_indicators = [
                    "sign up", "register", "create account", 
                    "get started", "join", "signup"
                ]
                
                found_indicators = [ind for ind in signup_indicators if ind in content]
                
                if found_indicators:
                    print(f"  ✅ 发现注册指标: {found_indicators}")
                    results[platform] = "可用"
                else:
                    print(f"  ⚠️ 未发现注册指标")
                    results[platform] = "可访问但无注册"
            else:
                print(f"  ❌ 访问失败: {r.status_code}")
                results[platform] = f"HTTP {r.status_code}"
                
        except Exception as e:
            print(f"  ❌ 异常: {e}")
            results[platform] = "异常"
    
    return results


def test_specific_signup_pages():
    """测试具体的注册页面"""
    print("\n🔧 测试具体的注册页面")
    print("=" * 60)
    
    real_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://www.google.com/",
    }
    
    signup_urls = {
        "cerebras": [
            "https://cloud.cerebras.ai/signup",
            "https://cloud.cerebras.ai/register",
            "https://cloud.cerebras.ai/auth/signup"
        ],
        "tavily": [
            "https://app.tavily.com/signup",
            "https://app.tavily.com/register",
            "https://auth.tavily.com/signup"
        ],
        "grok": [
            "https://grok.x.ai/signup",
            "https://grok.x.ai/register"
        ],
        "chatgpt": [
            "https://chat.openai.com/auth/signup",
            "https://chat.openai.com/signup"
        ],
        "cursor": [
            "https://cursor.sh/signup",
            "https://cursor.sh/register"
        ],
        "windsurf": [
            "https://windsurf.ai/signup",
            "https://windsurf.ai/register"
        ]
    }
    
    results = {}
    
    for platform, urls in signup_urls.items():
        print(f"\n🔄 测试 {platform} 注册页面...")
        
        platform_results = []
        
        for url in urls:
            print(f"  测试: {url}")
            
            try:
                r = requests.get(url, headers=real_headers, timeout=10)
                print(f"    状态: {r.status_code}")
                
                if r.status_code == 200:
                    content = r.text.lower()
                    
                    # 查找表单
                    if 'email' in content and ('password' in content or 'signup' in content):
                        print(f"    ✅ 发现注册表单")
                        platform_results.append(f"{url}: 可用")
                    else:
                        print(f"    ⚠️ 无注册表单")
                        platform_results.append(f"{url}: 无表单")
                else:
                    print(f"    ❌ 失败")
                    platform_results.append(f"{url}: {r.status_code}")
                    
            except Exception as e:
                print(f"    ❌ 异常: {e}")
                platform_results.append(f"{url}: 异常")
        
        results[platform] = platform_results
    
    return results


def check_executor_vs_requests():
    """检查executor和requests的差异"""
    print("\n🔧 检查executor和requests的差异")
    print("=" * 60)
    
    # 导入executor
    try:
        import sys
        import os
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from core.executors.protocol import ProtocolExecutor
        
        executor = ProtocolExecutor()
        
        test_url = "https://cloud.cerebras.ai"
        
        print(f"测试URL: {test_url}")
        
        # 测试executor
        print("\n🔄 使用ProtocolExecutor:")
        try:
            r1 = executor.get(test_url)
            print(f"  状态: {r1.status_code}")
            print(f"  内容长度: {len(r1.text)}")
            print(f"  Headers: {dict(r1.headers)}")
        except Exception as e:
            print(f"  异常: {e}")
        
        # 测试requests
        print("\n🔄 使用requests:")
        try:
            real_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            r2 = requests.get(test_url, headers=real_headers)
            print(f"  状态: {r2.status_code}")
            print(f"  内容长度: {len(r2.text)}")
            print(f"  Headers: {dict(r2.headers)}")
        except Exception as e:
            print(f"  异常: {e}")
        
        # 比较结果
        print("\n📊 比较:")
        if 'r1' in locals() and 'r2' in locals():
            print(f"  Executor状态: {r1.status_code}")
            print(f"  Requests状态: {r2.status_code}")
            print(f"  状态相同: {r1.status_code == r2.status_code}")
            print(f"  内容长度相同: {len(r1.text) == len(r2.text)}")
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")


def main():
    """主函数"""
    print("🎯 网络请求修复测试器")
    print("=" * 80)
    
    # 测试真实浏览器headers
    results1 = test_with_real_browser_headers()
    
    # 测试具体注册页面
    results2 = test_specific_signup_pages()
    
    # 检查executor差异
    check_executor_vs_requests()
    
    print(f"\n📊 测试结果总结:")
    print("=" * 80)
    
    print("主页访问结果:")
    for platform, result in results1.items():
        print(f"  {platform}: {result}")
    
    print("\n注册页面结果:")
    for platform, results in results2.items():
        print(f"  {platform}:")
        for result in results:
            print(f"    {result}")
    
    return 0


if __name__ == "__main__":
    exit(main())
