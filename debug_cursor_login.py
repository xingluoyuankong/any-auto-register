#!/usr/bin/env python3
"""
实际检查 Cursor 登录卡住的具体原因
分析网络请求、响应状态、控制台错误等
"""
import time
import json
from typing import Dict, List
from camoufox.sync_api import Camoufox

def analyze_cursor_login_stuck():
    """实际分析 Cursor 登录卡住的原因"""
    print("🔍 开始实际分析 Cursor 登录卡住问题...")
    
    with Camoufox(headless=False) as browser:
        page = browser.new_page()
        
        # 监听网络请求
        network_requests = []
        failed_requests = []
        
        def handle_request(request):
            network_requests.append({
                "url": request.url,
                "method": request.method,
                "time": time.time()
            })
            print(f"📤 请求: {request.method} {request.url}")
        
        def handle_response(response):
            print(f"📥 响应: {response.status} {response.url}")
            if response.status >= 400:
                failed_requests.append({
                    "url": response.url,
                    "status": response.status,
                    "status_text": response.status_text
                })
                print(f"❌ 失败请求: {response.status} {response.url}")
        
        def handle_console(msg):
            if msg.type in ["error", "warning"]:
                print(f"🔧 控制台 {msg.type}: {msg.text}")
        
        # 添加监听器
        page.on("request", handle_request)
        page.on("response", handle_response)
        page.on("console", handle_console)
        
        try:
            # 访问登录页面
            print("🌐 访问 Cursor 登录页面...")
            page.goto("https://cursor.com/login", wait_until="domcontentloaded")
            
            # 等待页面加载
            time.sleep(5)
            
            # 检查页面元素
            print("🔍 检查页面元素...")
            
            # 检查是否有登录表单
            email_input = page.query_selector('input[type="email"], input[name="email"]')
            if email_input:
                print("✅ 找到邮箱输入框")
            else:
                print("❌ 未找到邮箱输入框")
            
            # 检查是否有错误信息
            error_elements = page.query_selector('[class*="error"], [class*="alert"]')
            if error_elements:
                error_text = error_elements.inner_text()
                print(f"⚠️ 页面错误信息: {error_text}")
            
            # 检查网络连接状态
            print("🌐 检查网络连接...")
            
            # 尝试访问关键 API
            try:
                response = page.goto("https://cursor.com/api/auth/me", timeout=10000)
                if response:
                    print(f"API 响应状态: {response.status}")
                else:
                    print("❌ API 无响应")
            except Exception as e:
                print(f"❌ API 访问失败: {e}")
            
            # 检查 Cookie
            print("🍪 检查 Cookie...")
            cookies = page.context.cookies()
            cursor_cookies = [c for c in cookies if "cursor" in c["name"].lower()]
            print(f"找到 {len(cursor_cookies)} 个 Cursor 相关 Cookie")
            
            # 检查本地存储
            print("💾 检查本地存储...")
            try:
                local_storage = page.evaluate("() => Object.keys(localStorage)")
                session_storage = page.evaluate("() => Object.keys(sessionStorage)")
                print(f"localStorage: {local_storage}")
                print(f"sessionStorage: {session_storage}")
            except Exception as e:
                print(f"检查存储失败: {e}")
            
            # 等待用户操作或观察
            print("⏱️ 等待 30 秒观察页面状态...")
            time.sleep(30)
            
            # 最终检查
            print("🔍 最终状态检查...")
            current_url = page.url
            print(f"当前 URL: {current_url}")
            
            # 保存截图
            page.screenshot(path="cursor_login_debug.png")
            print("📸 已保存截图: cursor_login_debug.png")
            
            # 保存页面 HTML
            html_content = page.content()
            with open("cursor_login_debug.html", "w", encoding="utf-8") as f:
                f.write(html_content)
            print("📄 已保存页面 HTML: cursor_login_debug.html")
            
        except Exception as e:
            print(f"❌ 分析过程中出错: {e}")
            import traceback
            traceback.print_exc()
        
        # 输出分析结果
        print("\n" + "="*60)
        print("分析结果:")
        print("="*60)
        
        print(f"总网络请求数: {len(network_requests)}")
        print(f"失败请求数: {len(failed_requests)}")
        
        if failed_requests:
            print("\n失败的请求:")
            for req in failed_requests:
                print(f"  ❌ {req['status']} {req['url']}")
        
        # 检查常见问题
        print("\n常见问题检查:")
        
        # 检查 Cloudflare
        cf_requests = [r for r in network_requests if "cloudflare" in r["url"].lower()]
        if cf_requests:
            print(f"🌩️ 检测到 Cloudflare 请求: {len(cf_requests)} 个")
        
        # 检查 WorkOS
        workos_requests = [r for r in network_requests if "workos" in r["url"].lower()]
        if workos_requests:
            print(f"🔐 检测到 WorkOS 请求: {len(workos_requests)} 个")
        
        # 检查认证相关
        auth_requests = [r for r in network_requests if "auth" in r["url"].lower()]
        if auth_requests:
            print(f"🔑 检测到认证请求: {len(auth_requests)} 个")

def check_cursor_server_status():
    """检查 Cursor 服务器状态"""
    print("\n🌐 检查 Cursor 服务器状态...")
    
    import requests
    
    endpoints = [
        "https://cursor.com",
        "https://cursor.com/api/auth/me",
        "https://authenticator.cursor.sh/sign-up",
        "https://cursor.com/login"
    ]
    
    for endpoint in endpoints:
        try:
            response = requests.get(endpoint, timeout=10)
            print(f"✅ {endpoint}: {response.status_code} ({response.reason})")
        except requests.exceptions.Timeout:
            print(f"⏰ {endpoint}: 超时")
        except requests.exceptions.ConnectionError:
            print(f"❌ {endpoint}: 连接错误")
        except Exception as e:
            print(f"❌ {endpoint}: {e}")

def main():
    print("Cursor 登录问题实际分析工具")
    print("="*60)
    
    # 检查服务器状态
    check_cursor_server_status()
    
    # 分析登录页面
    analyze_cursor_login_stuck()
    
    print("\n" + "="*60)
    print("分析完成！请查看生成的文件:")
    print("- cursor_login_debug.png (截图)")
    print("- cursor_login_debug.html (页面源码)")
    print("="*60)

if __name__ == "__main__":
    main()
