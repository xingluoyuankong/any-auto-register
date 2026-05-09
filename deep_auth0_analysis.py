#!/usr/bin/env python3
"""
深度Auth0流程分析 - 检查完整HTML响应
找出真正的表单提交URL和参数
"""
import os
import sys
import re
import json
import secrets
import base64
import hashlib
import urllib.parse
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor


def deep_auth0_analysis():
    """深度分析Auth0流程"""
    print("🔍 深度Auth0流程分析")
    print("=" * 60)
    
    # Tavily配置
    AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
    AUTH0_BASE = "https://auth.tavily.com"
    APP_BASE = "https://app.tavily.com"
    REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
    
    try:
        executor = ProtocolExecutor()
        
        # 生成Auth0参数
        nonce = secrets.token_urlsafe(32)
        code_verifier = secrets.token_urlsafe(43)
        code_challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b'=').decode()
        state_val = base64.urlsafe_b64encode(
            json.dumps({"returnTo": f"{APP_BASE}/home"}).encode()
        ).rstrip(b'=').decode()
        
        params = {
            "client_id": AUTH0_CLIENT_ID, 
            "scope": "openid profile email",
            "response_type": "code", 
            "redirect_uri": REDIRECT_URI,
            "nonce": nonce, 
            "state": state_val,
            "screen_hint": "signup", 
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        
        print("🌐 获取Auth0登录页面...")
        r = executor.get(f"{AUTH0_BASE}/authorize", params=params)
        
        print(f"📊 响应状态: {r.status_code}")
        
        if r.status_code == 200:
            print("✅ 获取到登录页面，分析HTML内容...")
            
            # 保存完整HTML到文件
            with open("auth0_login_page.html", "w", encoding="utf-8") as f:
                f.write(r.text)
            print("📁 完整HTML已保存到 auth0_login_page.html")
            
            # 分析HTML内容
            html_content = r.text
            
            # 1. 查找所有form标签
            forms = re.findall(r'<form[^>]*>(.*?)</form>', html_content, re.DOTALL | re.IGNORECASE)
            print(f"\n📋 找到 {len(forms)} 个表单:")
            
            for i, form_content in enumerate(forms):
                print(f"\n--- 表单 {i+1} ---")
                
                # 提取action
                action_match = re.search(r'action=["\']([^"\']+)["\']', form_content, re.IGNORECASE)
                if action_match:
                    action = action_match.group(1)
                    print(f"Action: {action}")
                    
                    # 处理相对URL
                    if action.startswith('/'):
                        full_action = AUTH0_BASE + action
                        print(f"完整URL: {full_action}")
                else:
                    print("Action: 未找到")
                
                # 提取method
                method_match = re.search(r'method=["\']([^"\']+)["\']', form_content, re.IGNORECASE)
                method = method_match.group(1) if method_match else "GET"
                print(f"Method: {method}")
                
                # 提取所有input字段
                inputs = re.findall(r'<input[^>]*>', form_content, re.IGNORECASE)
                print(f"Input字段 ({len(inputs)} 个):")
                
                for input_tag in inputs:
                    name_match = re.search(r'name=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
                    type_match = re.search(r'type=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
                    value_match = re.search(r'value=["\']([^"\']*)["\']', input_tag, re.IGNORECASE)
                    
                    name = name_match.group(1) if name_match else ""
                    input_type = type_match.group(1) if type_match else ""
                    value = value_match.group(1) if value_match else ""
                    
                    if name:
                        print(f"  {name}: {input_type} = {value}")
            
            # 2. 查找特定的邮箱输入框
            email_inputs = re.findall(r'<input[^>]*name=["\'][^"\']*email[^"\']*["\'][^>]*>', html_content, re.IGNORECASE)
            print(f"\n📧 邮箱相关输入框 ({len(email_inputs)} 个):")
            for i, input_tag in enumerate(email_inputs):
                print(f"  邮箱输入 {i+1}: {input_tag}")
            
            # 3. 查找JavaScript中的AJAX调用
            ajax_calls = re.findall(r'(fetch\(|ajax\(|\.post\(|\.get\()[^;]+', html_content, re.IGNORECASE)
            print(f"\n🔄 AJAX调用 ({len(ajax_calls)} 个):")
            for i, ajax in enumerate(ajax_calls[:5]):  # 只显示前5个
                print(f"  AJAX {i+1}: {ajax.strip()}")
            
            # 4. 查找state相关的内容
            state_patterns = [
                r'state["\']?\s*[:=]\s*["\']([^"\']+)["\']',
                r'["\']state["\']\s*:\s*["\']([^"\']+)["\']',
                r'state=([^&\s]+)'
            ]
            
            print(f"\n📋 State相关内容:")
            for pattern in state_patterns:
                matches = re.findall(pattern, html_content, re.IGNORECASE)
                if matches:
                    print(f"  模式 {pattern}: {len(matches)} 个匹配")
                    for match in matches[:3]:  # 只显示前3个
                        print(f"    {match}")
            
            # 5. 查找可能的API端点
            api_endpoints = re.findall(r'["\'](/[^"\']*\.(?:json|api)[^"\']*)["\']', html_content, re.IGNORECASE)
            print(f"\n🔗 API端点 ({len(api_endpoints)} 个):")
            for endpoint in set(api_endpoints[:10]):  # 去重并只显示前10个
                full_url = AUTH0_BASE + endpoint if endpoint.startswith('/') else endpoint
                print(f"  {full_url}")
            
            return True
            
        else:
            print(f"❌ 意外的状态码: {r.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ 分析失败: {e}")
        import traceback
        print(traceback.format_exc())
        return False


def main():
    """主函数"""
    print("🎯 深度Auth0流程分析器")
    print("=" * 60)
    
    success = deep_auth0_analysis()
    
    if success:
        print("\n✅ 分析完成，请查看生成的HTML文件和输出")
        return 0
    else:
        print("\n❌ 分析失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
