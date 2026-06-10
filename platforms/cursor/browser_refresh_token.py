#!/usr/bin/env python3
"""
Cursor Token刷新工具 - 使用浏览器重新登录获取有效Token
复用 browser_oauth.py 和 browser_register.py 的能力
"""
import time
from camoufox.sync_api import Camoufox
from platforms.cursor.cursor_hack import hack_cursor_account

def refresh_token_with_browser(
    email: str,
    password: str = "",
    proxy: str = None,
    headless: bool = False,
    timeout: int = 120
) -> dict:
    """
    使用浏览器重新登录，获取新的有效Token
    
    Args:
        email: 要刷新的账号邮箱
        password: 密码（可选，如果不提供则需要人工输入）
        proxy: 代理地址
        headless: 是否无头模式
        timeout: 超时时间（秒）
    
    Returns:
        {"email": str, "token": str, "success": bool}
    """
    
    print(f"🔧 开始刷新Token: {email}")
    print("=" * 60)
    
    # 启动Camoufox浏览器
    browser_args = {}
    if proxy:
        browser_args["proxy"] = {"server": proxy}
    
    with Camoufox(headless=headless, **browser_args) as browser:
        # 创建页面并设置固定窗口大小(1000x700)
        page = browser.new_page(viewport={"width": 1000, "height": 700})
        
        print("📍 步骤1: 访问登录页面...")
        page.goto("https://authenticator.cursor.sh/")
        time.sleep(3)
        
        # 等待页面加载
        print("📍 步骤2: 等待页面加载...")
        page.wait_for_load_state("networkidle")
        
        # 检测是否有"Continue with Email"按钮
        email_btn_selectors = [
            'button:has-text("Continue with Email")',
            'button:has-text("Sign in with Email")',
            '[data-provider="email"]',
        ]
        
        email_btn = None
        for sel in email_btn_selectors:
            try:
                email_btn = page.query_selector(sel)
                if email_btn and email_btn.is_visible():
                    break
            except:
                continue
        
        if email_btn:
            print("📍 步骤3: 点击邮箱登录...")
            email_btn.click()
            time.sleep(2)
        else:
            print("⚠️ 未找到邮箱登录按钮，可能页面结构已改变")
            # 直接尝试填写邮箱输入框
        
        # 填写邮箱
        print(f"📍 步骤4: 填写邮箱: {email}")
        email_selectors = [
            'input[name="email"]',
            'input[type="email"]',
            'input[placeholder*="email" i]',
            'input#email',
        ]
        
        email_input = None
        for sel in email_selectors:
            try:
                email_input = page.query_selector(sel)
                if email_input and email_input.is_visible():
                    break
            except:
                continue
        
        if email_input:
            email_input.fill(email)
            time.sleep(1)
        else:
            print("❌ 未找到邮箱输入框")
            return {"email": email, "token": "", "success": False}
        
        # 点击Continue
        print("📍 步骤5: 点击继续...")
        continue_selectors = [
            'button[type="submit"]',
            'button:has-text("Continue")',
            'button:has-text("Next")',
        ]
        
        for sel in continue_selectors:
            try:
                btn = page.query_selector(sel)
                if btn and btn.is_visible():
                    btn.click()
                    break
            except:
                continue
        
        time.sleep(3)
        
        # 检查是否需要密码
        print("📍 步骤6: 等待密码输入或验证码...")
        
        # 等待页面变化
        for _ in range(30):  # 最多等30秒
            time.sleep(1)
            
            # 检查是否出现了密码输入框
            pwd_input = page.query_selector('input[type="password"]')
            if pwd_input and pwd_input.is_visible():
                if password:
                    print("📍 检测到密码输入框，填写密码...")
                    pwd_input.fill(password)
                    time.sleep(1)
                    
                    # 点击登录
                    login_btn = page.query_selector('button[type="submit"]')
                    if login_btn:
                        login_btn.click()
                else:
                    print("⚠️ 需要密码但未提供，请手动输入")
                    print("⏳ 等待人工操作...")
                    # 等待更长时间
                    time.sleep(60)
                break
            
            # 检查是否出现了验证码输入框
            code_input = page.query_selector('input[name="code"], input[name="otp"]')
            if code_input and code_input.is_visible():
                print("📍 检测到验证码输入框")
                print("⚠️ 请查看邮箱并输入验证码")
                # 这里可以集成邮箱自动获取验证码
                time.sleep(60)
                break
        
        # 等待登录完成，获取token
        print("📍 步骤7: 等待登录完成并获取Token...")
        
        token = ""
        deadline = time.time() + timeout
        
        while time.time() < deadline:
            # 从cookie获取token
            cookies = page.context.cookies()
            for cookie in cookies:
                if cookie.get("name") == "WorkosCursorSessionToken":
                    from urllib.parse import unquote
                    token = unquote(cookie.get("value", ""))
                    print(f"✅ 获取到新Token: {token[:50]}...")
                    break
            
            if token:
                break
            
            # 也从localStorage尝试
            try:
                ls_token = page.evaluate("""() => {
                    return localStorage.getItem('WorkosCursorSessionToken') || '';
                }""")
                if ls_token:
                    token = ls_token
                    print(f"✅ 从localStorage获取到Token: {token[:50]}...")
                    break
            except:
                pass
            
            time.sleep(2)
        
        if not token:
            print("❌ 未能获取到Token")
            return {"email": email, "token": "", "success": False}
        
        print("\n" + "=" * 60)
        print("🎉 Token刷新成功!")
        print("=" * 60)
        print(f"📧 邮箱: {email}")
        print(f"🔑 Token: {token[:50]}...")
        
        # 自动更新本地配置
        print("\n📍 步骤8: 自动更新本地Cursor配置...")
        success, message = hack_cursor_account(token, email)
        
        if success:
            print(f"✅ 本地配置更新成功: {message}")
        else:
            print(f"⚠️ 本地配置更新失败: {message}")
        
        return {
            "email": email,
            "token": token,
            "success": True,
            "config_updated": success
        }

# 便捷函数
def refresh_and_switch(email: str, password: str = "", headless: bool = False) -> bool:
    """刷新token并切换到该账号"""
    result = refresh_token_with_browser(email, password, headless=headless)
    return result.get("success", False)

if __name__ == "__main__":
    # 测试刷新elonore7ef593@dc.dogmrp.com的token
    test_email = "elonore7ef593@dc.dogmrp.com"
    test_password = ""  # 如果有密码可以填上
    
    print("🔧 Cursor Token刷新工具")
    print("=" * 60)
    print(f"目标账号: {test_email}")
    print("注意: 会在浏览器中打开Cursor登录页面，请完成登录")
    print("=" * 60)
    
    result = refresh_token_with_browser(test_email, test_password, headless=False)
    
    if result["success"]:
        print(f"\n✅ 成功! 新Token: {result['token'][:50]}...")
    else:
        print("\n❌ 失败，未能获取新Token")
