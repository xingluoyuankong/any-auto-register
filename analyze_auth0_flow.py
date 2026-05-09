#!/usr/bin/env python3
"""
深度分析Tavily Auth0注册流程
找出真正的流程设计问题
"""
import os
import sys
import time
import json
import re
import secrets
import base64
import hashlib
import urllib.parse
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver


def analyze_tavily_auth0_flow():
    """深度分析Tavily的Auth0流程"""
    print("🔍 深度分析Tavily Auth0注册流程")
    print("=" * 60)
    
    # Tavily配置
    AUTH0_CLIENT_ID = "RRIAvvXNFxpfTWIozX1mXqLnyUmYSTrQ"
    AUTH0_BASE = "https://auth.tavily.com"
    APP_BASE = "https://app.tavily.com"
    REDIRECT_URI = "https://app.tavily.com/api/auth/callback"
    TURNSTILE_SITEKEY = "0x4AAAAAAAQFNSW6xordsuIq"
    
    try:
        # 初始化执行器
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        print("📡 分析Step 1: 授权流程...")
        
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
        
        print(f"📋 授权参数:")
        print(f"   client_id: {AUTH0_CLIENT_ID}")
        print(f"   redirect_uri: {REDIRECT_URI}")
        print(f"   screen_hint: signup")
        print(f"   state: {state_val[:50]}...")
        
        # Step 1: 发起授权请求
        print(f"\n🌐 发起授权请求: {AUTH0_BASE}/authorize")
        r1 = executor.get(f"{AUTH0_BASE}/authorize", params=params)
        
        print(f"📊 Step 1 响应分析:")
        print(f"   状态码: {r1.status_code}")
        print(f"   Content-Type: {r1.headers.get('content-type', 'N/A')}")
        
        # 检查是否有Set-Cookie头
        set_cookie = r1.headers.get('set-cookie', '')
        if set_cookie:
            print(f"   🍪 Set-Cookie: {set_cookie[:100]}...")
        else:
            print("   ⚠️ 没有Set-Cookie头 - 这可能是问题所在!")
        
        # 检查响应内容
        if r1.status_code == 200:
            print("   ✅ 返回200 - 可能是登录页面")
            
            # 检查是否包含登录表单
            if 'name="email"' in r1.text:
                print("   ✅ 包含邮箱输入框 - 这是正确的登录页面")
                
                # 提取action URL
                action_match = re.search(r'action="([^"]+)"', r1.text)
                if action_match:
                    action_url = action_match.group(1)
                    print(f"   🎯 表单action: {action_url}")
                    
                    # 分析这个action URL
                    if action_url.startswith('/'):
                        action_url = AUTH0_BASE + action_url
                        print(f"   🎯 完整action URL: {action_url}")
                    
                    print(f"\n🔍 发现真正的问题!")
                    print(f"   ❌ 我们直接POST到 /u/signup/identifier")
                    print(f"   ✅ 但应该POST到: {action_url}")
                    
                    return action_url
                else:
                    print("   ⚠️ 未找到表单action")
            else:
                print("   ⚠️ 不包含邮箱输入框 - 可能不是预期的页面")
        
        elif r1.status_code == 302:
            location = r1.headers.get('location', '')
            print(f"   🔄 重定向到: {location}")
            
            # 提取state
            m = re.search(r'[?&]state=([^&]+)', location)
            if m:
                state = urllib.parse.unquote(m.group(1))
                print(f"   📋 提取的state: {state[:50]}...")
                return state
        else:
            print(f"   ❌ 意外的状态码: {r1.status_code}")
        
        print(f"\n📄 响应内容前500字符:")
        print(r1.text[:500])
        
        return None
        
    except Exception as e:
        print(f"❌ 分析过程异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return None


def test_correct_flow():
    """测试正确的Auth0流程"""
    print("\n🧪 测试正确的Auth0流程")
    print("=" * 60)
    
    # 获取正确的action URL
    action_url = analyze_tavily_auth0_flow()
    
    if not action_url:
        print("❌ 无法获取正确的action URL")
        return False
    
    print(f"\n✅ 发现正确的action URL: {action_url}")
    print("🔄 这解释了为什么Step 3总是失败!")
    print("💡 解决方案: 修改Step 3使用正确的URL")
    
    return True


def main():
    """主函数"""
    print("🎯 Tavily Auth0流程深度分析器")
    print("=" * 60)
    
    success = test_correct_flow()
    
    if success:
        print("\n🎉 成功发现Auth0流程问题!")
        print("✅ 现在可以修复Tavily注册协议")
        return 0
    else:
        print("\n❌ 未能发现Auth0流程问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
