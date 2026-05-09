#!/usr/bin/env python3
"""
快速测试所有平台的注册状态
基于系统性分析的发现，找到真正可用的平台
"""
import os
import sys
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor


def quick_test_all_platforms():
    """快速测试所有平台的注册状态"""
    print("🚀 快速测试所有平台的注册状态")
    print("=" * 60)
    print("📋 基于系统性分析发现Tavily系统有问题")
    print("📋 寻找真正可用的注册平台")
    print("=" * 60)
    
    platforms = {
        "cerebras": {
            "url": "https://cloud.cerebras.ai",
            "registration_urls": ["/signup", "/register", "/auth/signup"]
        },
        "tavily": {
            "url": "https://app.tavily.com", 
            "registration_urls": ["/signup", "/register", "/auth/signup"]
        },
        "grok": {
            "url": "https://grok.x.ai",
            "registration_urls": ["/signup", "/register"]
        },
        "chatgpt": {
            "url": "https://chat.openai.com",
            "registration_urls": ["/auth/signup", "/signup"]
        },
        "cursor": {
            "url": "https://cursor.sh",
            "registration_urls": ["/signup", "/register"]
        },
        "windsurf": {
            "url": "https://windsurf.ai",
            "registration_urls": ["/signup", "/register"]
        }
    }
    
    results = {}
    executor = ProtocolExecutor()
    
    for platform_name, platform_info in platforms.items():
        print(f"\n🔍 测试平台: {platform_name}")
        
        platform_result = {
            "main_url": platform_info["url"],
            "main_status": None,
            "registration_results": [],
            "available": False
        }
        
        # 测试主页
        try:
            r = executor.get(platform_info["url"])
            platform_result["main_status"] = r.status_code
            print(f"  主页状态: {r.status_code}")
            
            if r.status_code == 200:
                # 检查主页内容
                content = r.text.lower()
                registration_keywords = ['sign up', 'register', 'create account', 'join', 'get started']
                found_keywords = [kw for kw in registration_keywords if kw in content]
                
                if found_keywords:
                    print(f"  ✅ 发现注册关键词: {found_keywords}")
                    platform_result["available"] = True
                else:
                    print(f"  ⚠️ 未发现注册关键词")
            
            # 测试注册页面
            for reg_url in platform_info["registration_urls"]:
                try:
                    full_url = platform_info["url"] + reg_url
                    r_reg = executor.get(full_url)
                    
                    reg_result = {
                        "url": full_url,
                        "status": r_reg.status_code
                    }
                    
                    if r_reg.status_code == 200:
                        print(f"  ✅ 注册页面可用: {full_url}")
                        platform_result["available"] = True
                    elif r_reg.status_code == 400:
                        print(f"  ❌ 注册页面400错误: {full_url} (系统问题)")
                    else:
                        print(f"  ❌ 注册页面失败: {full_url} ({r_reg.status_code})")
                    
                    platform_result["registration_results"].append(reg_result)
                    
                except Exception as e:
                    print(f"  ❌ 注册页面异常: {reg_url} - {e}")
                    platform_result["registration_results"].append({
                        "url": reg_url,
                        "status": "ERROR",
                        "error": str(e)
                    })
        
        except Exception as e:
            print(f"  ❌ 主页访问异常: {e}")
            platform_result["main_status"] = "ERROR"
        
        results[platform_name] = platform_result
    
    # 分析结果
    print(f"\n📊 测试结果分析")
    print("=" * 60)
    
    available_platforms = []
    unavailable_platforms = []
    system_error_platforms = []
    
    for platform_name, result in results.items():
        if result["available"]:
            available_platforms.append(platform_name)
            print(f"✅ {platform_name}: 可用")
        else:
            unavailable_platforms.append(platform_name)
            
            # 检查是否有系统错误
            has_system_error = any(
                reg_result.get("status") == 400 
                for reg_result in result["registration_results"]
            )
            
            if has_system_error:
                system_error_platforms.append(platform_name)
                print(f"❌ {platform_name}: 系统错误 (400)")
            else:
                print(f"❌ {platform_name}: 不可用")
    
    print(f"\n📊 总结")
    print(f"✅ 可用平台: {len(available_platforms)} 个")
    print(f"❌ 不可用平台: {len(unavailable_platforms)} 个")
    print(f"🔧 系统错误平台: {len(system_error_platforms)} 个")
    
    if available_platforms:
        print(f"\n🎯 推荐测试平台: {available_platforms[0]}")
        
        # 详细显示推荐平台的信息
        recommended = results[available_platforms[0]]
        print(f"  主页: {recommended['main_url']}")
        print(f"  状态: {recommended['main_status']}")
        
        available_reg_pages = [
            reg for reg in recommended["registration_results"] 
            if reg.get("status") == 200
        ]
        
        if available_reg_pages:
            print(f"  可用注册页面: {available_reg_pages[0]['url']}")
    
    if system_error_platforms:
        print(f"\n⚠️ 系统错误平台 (可能暂时不可用):")
        for platform in system_error_platforms:
            print(f"  - {platform}")
    
    # 保存结果
    result_data = {
        "timestamp": datetime.now().isoformat(),
        "results": results,
        "available_platforms": available_platforms,
        "unavailable_platforms": unavailable_platforms,
        "system_error_platforms": system_error_platforms
    }
    
    filename = f"platforms_test_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(result_data, f, indent=2)
    
    print(f"\n📁 结果已保存到: {filename}")
    
    return {
        "available_platforms": available_platforms,
        "unavailable_platforms": unavailable_platforms,
        "system_error_platforms": system_error_platforms,
        "results": results
    }


def main():
    """主函数"""
    print("🎯 所有平台快速测试器")
    print("=" * 60)
    
    result = quick_test_all_platforms()
    
    if result["available_platforms"]:
        print(f"\n🎉 找到可用平台!")
        print(f"✅ 可用平台: {result['available_platforms']}")
        if result["system_error_platforms"]:
            print(f"⚠️ 系统错误平台: {result['system_error_platforms']}")
        return 0
    else:
        print(f"\n❌ 所有平台都不可用")
        if result["system_error_platforms"]:
            print(f"⚠️ {len(result['system_error_platforms'])} 个平台有系统错误")
        return 1


if __name__ == "__main__":
    sys.exit(main())
