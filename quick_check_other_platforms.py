#!/usr/bin/env python3
"""
快速检查其他平台的注册问题
"""
import requests


def quick_check_platforms():
    """快速检查各平台状态"""
    print("🔍 快速检查各平台状态")
    print("=" * 60)
    
    platforms = {
        "grok": {
            "url": "https://grok.x.ai",
            "signup_urls": ["/signup", "/register"]
        },
        "chatgpt": {
            "url": "https://chat.openai.com", 
            "signup_urls": ["/auth/signup", "/signup"]
        },
        "cursor": {
            "url": "https://cursor.sh",
            "signup_urls": ["/signup", "/register"]
        }
    }
    
    results = {}
    
    for platform, info in platforms.items():
        print(f"\n🔄 检查 {platform}...")
        
        try:
            # 检查主页
            r_main = requests.get(info["url"], timeout=10)
            print(f"  主页: {r_main.status_code}")
            
            # 检查注册页面
            for signup_path in info["signup_urls"]:
                try:
                    r_signup = requests.get(info["url"] + signup_path, timeout=10)
                    print(f"  {signup_path}: {r_signup.status_code}")
                    
                    if r_signup.status_code == 200:
                        results[platform] = "可用"
                        break
                    elif r_signup.status_code == 403:
                        results[platform] = "访问受限"
                    elif r_signup.status_code == 404:
                        results[platform] = "页面不存在"
                    else:
                        results[platform] = f"HTTP {r_signup.status_code}"
                        
                except:
                    results[platform] = "访问异常"
                    
        except Exception as e:
            print(f"  主页访问异常: {e}")
            results[platform] = "访问异常"
    
    return results


def main():
    """主函数"""
    print("🎯 其他平台快速检查器")
    print("=" * 60)
    
    results = quick_check_platforms()
    
    print(f"\n📊 检查结果:")
    print("-" * 60)
    for platform, status in results.items():
        print(f"{platform}: {status}")
    
    return 0


if __name__ == "__main__":
    exit(main())
