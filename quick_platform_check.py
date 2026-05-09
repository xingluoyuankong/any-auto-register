#!/usr/bin/env python3
"""
快速检查所有平台的注册可用性
找出真正可注册的平台
"""
import os
import sys
import requests
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor


def check_platform_registration(platform_name, platform_info):
    """检查平台注册可用性"""
    print(f"\n🔍 检查 {platform_name}...")
    
    try:
        executor = ProtocolExecutor()
        
        # 基本检查：访问主页
        if 'base_url' in platform_info:
            base_url = platform_info['base_url']
            print(f"  访问主页: {base_url}")
            
            try:
                r = executor.get(base_url)
                print(f"  主页状态: {r.status_code}")
                
                if r.status_code == 200:
                    # 检查是否有注册相关内容
                    content = r.text.lower()
                    registration_keywords = ['sign up', 'register', 'create account', 'join', 'get started']
                    
                    found_keywords = []
                    for keyword in registration_keywords:
                        if keyword in content:
                            found_keywords.append(keyword)
                    
                    if found_keywords:
                        print(f"  ✅ 发现注册关键词: {found_keywords}")
                        return {'available': True, 'keywords': found_keywords}
                    else:
                        print(f"  ⚠️ 未发现注册关键词")
                        return {'available': False, 'reason': 'no_registration_keywords'}
                else:
                    print(f"  ❌ 主页访问失败")
                    return {'available': False, 'reason': f'homepage_failed_{r.status_code}'}
                    
            except Exception as e:
                print(f"  ❌ 访问异常: {e}")
                return {'available': False, 'reason': 'access_exception'}
        
        # 检查特定的注册端点
        if 'registration_endpoints' in platform_info:
            for endpoint in platform_info['registration_endpoints']:
                try:
                    full_url = endpoint if endpoint.startswith('http') else base_url + endpoint
                    print(f"  测试端点: {full_url}")
                    
                    r = executor.get(full_url)
                    if r.status_code == 200:
                        print(f"  ✅ 端点可用: {full_url}")
                        return {'available': True, 'endpoint': full_url}
                    else:
                        print(f"  ❌ 端点失败: {r.status_code}")
                        
                except Exception as e:
                    print(f"  ❌ 端点异常: {e}")
        
        return {'available': False, 'reason': 'no_valid_endpoints'}
        
    except Exception as e:
        print(f"  ❌ 检查异常: {e}")
        return {'available': False, 'reason': 'check_exception'}


def main():
    """主函数"""
    print("🎯 快速平台注册可用性检查")
    print("=" * 60)
    
    # 定义要检查的平台
    platforms = {
        'cerebras': {
            'base_url': 'https://cloud.cerebras.ai',
            'registration_endpoints': [
                '/signup',
                '/register',
                '/auth/signup'
            ]
        },
        'grok': {
            'base_url': 'https://grok.x.ai',
            'registration_endpoints': [
                '/signup',
                '/register'
            ]
        },
        'chatgpt': {
            'base_url': 'https://chat.openai.com',
            'registration_endpoints': [
                '/auth/signup',
                '/signup'
            ]
        },
        'cursor': {
            'base_url': 'https://cursor.sh',
            'registration_endpoints': [
                '/signup',
                '/register'
            ]
        },
        'windsurf': {
            'base_url': 'https://windsurf.ai',
            'registration_endpoints': [
                '/signup',
                '/register'
            ]
        }
    }
    
    available_platforms = []
    unavailable_platforms = []
    
    for platform_name, platform_info in platforms.items():
        result = check_platform_registration(platform_name, platform_info)
        
        if result['available']:
            available_platforms.append((platform_name, result))
            print(f"✅ {platform_name} 可注册")
        else:
            unavailable_platforms.append((platform_name, result))
            print(f"❌ {platform_name} 不可注册: {result['reason']}")
    
    print(f"\n📊 检查结果:")
    print(f"✅ 可注册平台: {len(available_platforms)} 个")
    for platform, result in available_platforms:
        print(f"  - {platform}: {result}")
    
    print(f"❌ 不可注册平台: {len(unavailable_platforms)} 个")
    for platform, result in unavailable_platforms:
        print(f"  - {platform}: {result['reason']}")
    
    if available_platforms:
        print(f"\n🎯 推荐测试平台: {available_platforms[0][0]}")
        return 0
    else:
        print(f"\n❌ 所有平台都不可注册")
        return 1


if __name__ == "__main__":
    sys.exit(main())
