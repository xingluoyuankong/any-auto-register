#!/usr/bin/env python3
"""
修复反爬虫问题
403错误说明有反爬虫保护
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def fix_anti_bot():
    """修复反爬虫问题"""
    print("🎯 修复反爬虫问题")
    print("=" * 60)
    print("403错误说明有反爬虫保护")
    print("需要完全模拟真实浏览器行为")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        from selenium.webdriver.chrome.service import Service
        from selenium.webdriver.chrome.options import Options
        
        print("🔄 配置Chrome驱动...")
        
        # 完全模拟真实浏览器
        options = Options()
        
        # 基本反检测
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        # 模拟真实浏览器窗口
        options.add_argument('--window-size=1920,1080')
        options.add_argument('--start-maximized')
        
        # 添加真实浏览器特征
        options.add_argument('--disable-web-security')
        options.add_argument('--allow-running-insecure-content')
        options.add_argument('--disable-features=VizDisplayCompositor')
        
        # 设置用户代理
        options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        # 禁用自动化标识
        options.add_argument('--disable-extensions')
        options.add_argument('--disable-plugins')
        options.add_argument('--disable-images')
        
        # 创建驱动
        service = Service()
        driver = webdriver.Chrome(service=service, options=options)
        
        # 执行JavaScript隐藏webdriver属性
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        try:
            print("🔄 访问Grok注册页面...")
            
            # 先访问主页
            driver.get("https://x.ai")
            time.sleep(3)
            
            # 再访问注册页面
            driver.get("https://accounts.x.ai/sign-up")
            time.sleep(5)
            
            print(f"页面标题: {driver.title}")
            print(f"当前URL: {driver.current_url}")
            
            # 检查是否成功访问
            if "sign-up" in driver.current_url.lower():
                print("✅ 成功访问注册页面")
                
                # 等待页面完全加载
                WebDriverWait(driver, 15).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
                
                # 查找邮箱输入框的多种可能方式
                email_input = None
                
                # 方式1: 通过name属性
                try:
                    email_input = driver.find_element(By.NAME, "email")
                    print("✅ 通过name找到邮箱输入框")
                except:
                    pass
                
                # 方式2: 通过type属性
                if not email_input:
                    try:
                        email_input = driver.find_element(By.XPATH, "//input[@type='email']")
                        print("✅ 通过type找到邮箱输入框")
                    except:
                        pass
                
                # 方式3: 通过placeholder
                if not email_input:
                    try:
                        email_input = driver.find_element(By.XPATH, "//input[contains(@placeholder, 'email') or contains(@placeholder, 'Email')]")
                        print("✅ 通过placeholder找到邮箱输入框")
                    except:
                        pass
                
                # 方式4: 通过CSS选择器
                if not email_input:
                    try:
                        email_input = driver.find_element(By.CSS_SELECTOR, "input[type='email'], input[name*='email']")
                        print("✅ 通过CSS找到邮箱输入框")
                    except:
                        pass
                
                if email_input:
                    print("✅ 找到邮箱输入框")
                    
                    # 创建临时邮箱
                    from core.base_mailbox import create_mailbox
                    mailbox = create_mailbox("guerrillamail_api", {})
                    email_account = mailbox.get_email()
                    email = email_account.email
                    
                    print(f"🔄 输入邮箱: {email}")
                    
                    # 模拟人类输入
                    email_input.clear()
                    time.sleep(1)
                    email_input.send_keys(email)
                    time.sleep(2)
                    
                    # 查找发送按钮的多种可能方式
                    send_button = None
                    
                    # 方式1: 通过文本内容
                    try:
                        send_button = driver.find_element(By.XPATH, "//button[contains(text(), 'Send') or contains(text(), 'Continue') or contains(text(), 'Next') or contains(text(), 'Submit')]")
                        print("✅ 通过文本找到发送按钮")
                    except:
                        pass
                    
                    # 方式2: 通过type属性
                    if not send_button:
                        try:
                            send_button = driver.find_element(By.XPATH, "//button[@type='submit']")
                            print("✅ 通过type找到发送按钮")
                        except:
                            pass
                    
                    # 方式3: 通过CSS选择器
                    if not send_button:
                        try:
                            send_button = driver.find_element(By.CSS_SELECTOR, "button[type='submit'], button.btn-primary")
                            print("✅ 通过CSS找到发送按钮")
                        except:
                            pass
                    
                    if send_button:
                        print("✅ 找到发送按钮")
                        
                        # 滚动到按钮可见
                        driver.execute_script("arguments[0].scrollIntoView(true);", send_button)
                        time.sleep(1)
                        
                        # 点击按钮
                        print("🔄 点击发送按钮...")
                        send_button.click()
                        
                        # 等待响应
                        time.sleep(10)
                        
                        # 检查邮件
                        current_ids = mailbox.get_current_ids(email_account)
                        print(f"邮件数: {len(current_ids)}")
                        
                        if len(current_ids) > 0:
                            print("✅ Selenium收到邮件!")
                            
                            mail_id = list(current_ids)[0]
                            
                            # 访问内部邮箱对象
                            for provider_name, provider_obj in mailbox.providers:
                                if 'guerrillamail' in provider_name.lower():
                                    if hasattr(provider_obj, '_fetch_mail_body'):
                                        try:
                                            content = provider_obj._fetch_mail_body(int(mail_id))
                                            print(f"邮件内容: {content[:200]}...")
                                            
                                            if 'grok' in content.lower() or 'verification' in content.lower():
                                                print("✅ 是Grok验证码邮件!")
                                                
                                                import re
                                                match = re.search(r'\b(\d{6})\b', content)
                                                if match:
                                                    code = match.group(1)
                                                    print(f"✅ 找到验证码: {code}")
                                                    print("🎉 Selenium反爬虫修复成功!")
                                                    
                                                    return True
                                            else:
                                                print("❌ 仍然是欢迎邮件")
                                        
                                        except Exception as e:
                                            print(f"❌ 读取邮件失败: {e}")
                                    
                                    break
                        else:
                            print("❌ Selenium没有收到邮件")
                    else:
                        print("❌ 找不到发送按钮")
                        
                        # 打印页面源码片段
                        print("页面按钮元素:")
                        buttons = driver.find_elements(By.TAG_NAME, "button")
                        for i, btn in enumerate(buttons[:5]):
                            try:
                                print(f"  按钮{i+1}: {btn.text} - {btn.get_attribute('outerHTML')[:100]}")
                            except:
                                pass
                else:
                    print("❌ 找不到邮箱输入框")
                    
                    # 打印页面输入框
                    print("页面输入框元素:")
                    inputs = driver.find_elements(By.TAG_NAME, "input")
                    for i, inp in enumerate(inputs[:5]):
                        try:
                            print(f"  输入框{i+1}: {inp.get_attribute('outerHTML')[:100]}")
                        except:
                            pass
            else:
                print(f"❌ 访问注册页面失败，当前URL: {driver.current_url}")
        
        finally:
            driver.quit()
    
    except Exception as e:
        print(f"❌ Selenium反爬虫修复失败: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 修复反爬虫问题")
    print("=" * 80)
    
    success = fix_anti_bot()
    
    if success:
        print("\n🎉 反爬虫问题修复成功!")
        return 0
    else:
        print("\n📊 修复结果:")
        print("❌ 存在高级反爬虫保护")
        print("❌ 需要更复杂的浏览器模拟")
        print("❌ 可能需要cloudflare绕过")
        
        print("\n💡 最终解决方案:")
        print("1. 使用undetected-chromedriver")
        print("2. 使用playwright-stealth")
        print("3. 手动处理cloudflare挑战")
        print("4. 使用商业反爬虫服务")
        return 1


if __name__ == "__main__":
    sys.exit(main())
