#!/usr/bin/env python3
"""
深度分析Cerebras Stytch SDK问题
检查真实的前端实现，找出正确的SDK客户端头格式
"""
import os
import sys
import re
import json
import base64
import uuid
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor


def analyze_cerebras_frontend():
    """分析Cerebras前端实现"""
    print("🔍 分析Cerebras前端Stytch实现")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 获取Cerebras登录页面
        print("🌐 获取Cerebras登录页面...")
        r = executor.get("https://cloud.cerebras.ai")
        
        if r.status_code == 200:
            print("✅ 获取Cerebras页面成功")
            
            # 保存页面内容
            with open("cerebras_login_page.html", "w", encoding="utf-8") as f:
                f.write(r.text)
            print("📁 页面已保存到 cerebras_login_page.html")
            
            # 分析页面内容
            html_content = r.text
            
            # 1. 查找Stytch相关配置
            stytch_patterns = [
                r'stytch\.com[^"\']*',
                r'stytch[^"\']*\.js',
                r'public-token[^"\']*',
                r'stytch.*?token[^"\']*',
                r'STYTCH[^"\']*',
            ]
            
            print("\n📋 Stytch相关配置:")
            for pattern in stytch_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                if matches:
                    print(f"  模式 {pattern}: {len(matches)} 个匹配")
                    for match in set(matches[:5]):  # 去重并只显示前5个
                        print(f"    {match}")
            
            # 2. 查找JavaScript中的SDK客户端生成代码
            sdk_patterns = [
                r'x-sdk-client[^"\']*',
                r'sdk.client[^"\']*',
                r'clientSdk[^"\']*',
                r'sdk_client[^"\']*',
            ]
            
            print("\n📋 SDK客户端相关:")
            for pattern in sdk_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                if matches:
                    print(f"  模式 {pattern}: {len(matches)} 个匹配")
                    for match in set(matches[:3]):
                        print(f"    {match}")
            
            # 3. 查找可能的JavaScript代码块
            js_blocks = re.findall(r'<script[^>]*>(.*?)</script>', html_content, re.DOTALL | re.IGNORECASE)
            print(f"\n📋 找到 {len(js_blocks)} 个JavaScript块")
            
            for i, js_content in enumerate(js_blocks[:10]):  # 只分析前10个
                if 'stytch' in js_content.lower() or 'sdk' in js_content.lower():
                    print(f"\n--- JavaScript块 {i+1} (包含stytch/sdk) ---")
                    
                    # 查找客户端生成逻辑
                    if 'x-sdk-client' in js_content.lower():
                        print("  ✅ 包含x-sdk-client")
                        
                        # 提取相关的代码片段
                        lines = js_content.split('\n')
                        for line_num, line in enumerate(lines):
                            if 'x-sdk-client' in line.lower() or 'sdk.client' in line.lower():
                                print(f"    行 {line_num}: {line.strip()}")
                    
                    # 查找token相关
                    if 'public-token' in js_content.lower():
                        print("  ✅ 包含public-token")
                        
                        lines = js_content.split('\n')
                        for line_num, line in enumerate(lines):
                            if 'public-token' in line.lower():
                                print(f"    行 {line_num}: {line.strip()}")
            
            # 4. 查找网络请求
            network_patterns = [
                r'fetch\([^)]*stytch[^)]*\)',
                r'ajax\([^)]*stytch[^)]*\)',
                r'otps/email[^)]*\)',
            ]
            
            print("\n📋 网络请求相关:")
            for pattern in network_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                if matches:
                    print(f"  模式 {pattern}: {len(matches)} 个匹配")
                    for match in matches[:3]:
                        print(f"    {match}")
            
            return True
            
        else:
            print(f"❌ 获取Cerebras页面失败: {r.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ 分析失败: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def test_stytch_direct():
    """直接测试Stytch API"""
    print("\n🧪 直接测试Stytch API")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 测试不同的请求方式
        test_cases = [
            {
                "name": "无SDK客户端头",
                "headers": {
                    "content-type": "application/json",
                    "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
                }
            },
            {
                "name": "简单SDK客户端头",
                "headers": {
                    "content-type": "application/json",
                    "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
                    "x-sdk-client": base64.b64encode(json.dumps({
                        "client_sdk_type": "javascript"
                    }).encode()).decode(),
                }
            },
            {
                "name": "完整浏览器头",
                "headers": {
                    "content-type": "application/json",
                    "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
                    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "accept": "application/json",
                    "accept-language": "en-US,en;q=0.9",
                    "origin": "https://cloud.cerebras.ai",
                    "referer": "https://cloud.cerebras.ai/",
                }
            },
        ]
        
        test_email = "test@example.com"
        
        for i, test_case in enumerate(test_cases):
            print(f"\n📋 测试用例 {i+1}: {test_case['name']}")
            
            try:
                r = executor.post(
                    "https://web.stytch.com/sdk/v1/otps/email/login_or_create",
                    headers=test_case['headers'],
                    data=json.dumps({
                        "email": test_email,
                        "login_expiration_minutes": 30,
                        "signup_expiration_minutes": 30,
                    })
                )
                
                print(f"  响应状态: {r.status_code}")
                
                try:
                    data = r.json()
                    print(f"  响应数据: {data}")
                    
                    if r.status_code == 200:
                        print(f"  ✅ {test_case['name']} 成功!")
                        return True
                    else:
                        error = data.get("error_message", "") or data.get("error_type", "")
                        print(f"  ❌ {test_case['name']} 失败: {error}")
                        
                except Exception:
                    print(f"  响应内容: {r.text[:200]}...")
                    
            except Exception as e:
                print(f"  ❌ {test_case['name']} 异常: {e}")
        
        return False
        
    except Exception as e:
        print(f"❌ 直接测试失败: {e}")
        return False


def main():
    """主函数"""
    print("🎯 Cerebras Stytch深度分析器")
    print("=" * 60)
    
    success1 = analyze_cerebras_frontend()
    success2 = test_stytch_direct()
    
    if success1 or success2:
        print("\n✅ 分析完成，已收集有用信息")
        return 0
    else:
        print("\n❌ 分析未能解决问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
