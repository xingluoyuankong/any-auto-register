#!/usr/bin/env python3
"""
检查浏览器要求
是否需要JavaScript、cookies、session等
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def check_browser_requirements():
    """检查浏览器要求"""
    print("🎯 检查浏览器要求")
    print("=" * 60)
    print("分析为什么可视浏览器可以，自动化不行")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 检查1: Session和Cookies
    print("\n🔍 检查1: Session和Cookies")
    print("-" * 40)
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    print(f"Session cookies: {grok.s.cookies}")
    print(f"Session cookies dict: {dict(grok.s.cookies)}")
    
    # 检查2: 需要先访问注册页面建立session
    print("\n🔍 检查2: 需要先访问注册页面建立session")
    print("-" * 40)
    
    try:
        # 先访问注册页面
        print("🔄 访问注册页面...")
        response = grok.s.get("https://accounts.x.ai/sign-up")
        print(f"注册页面状态: {response.status_code}")
        print(f"注册页面cookies: {dict(grok.s.cookies)}")
        
        # 检查页面内容
        if response.status_code == 200:
            print("✅ 成功访问注册页面")
            
            # 检查是否有JavaScript或token
            content = response.text
            if 'csrf' in content.lower():
                print("⚠️ 页面包含CSRF token")
            if 'javascript' in content.lower():
                print("⚠️ 页面需要JavaScript")
            
            # 现在尝试发送OTP
            mailbox = create_mailbox("guerrillamail_api", {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"测试邮箱: {email}")
            
            print("🔄 发送OTP（访问页面后）...")
            result = grok.step1_send_otp(email)
            print(f"✅ 发送成功: {result}")
            
            time.sleep(10)
            
            current_ids = mailbox.get_current_ids(email_account)
            print(f"邮件数: {len(current_ids)}")
            
            if len(current_ids) > 0:
                print("✅ 访问页面后收到邮件!")
                
                # 检查邮件内容
                mail_id = list(current_ids)[0]
                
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
                                        
                                        step2_result = grok.step2_verify_otp(email, code, result)
                                        step3_result = grok.step3_signup(step2_result)
                                        step4_result = grok.step4_set_cookies(step3_result)
                                        print("🎉 访问页面后注册成功!")
                                        
                                        return True
                                else:
                                    print("❌ 仍然是欢迎邮件")
                            
                            except Exception as e:
                                print(f"❌ 读取邮件失败: {e}")
                        
                        break
            else:
                print("❌ 访问页面后仍然没有邮件")
        
        else:
            print(f"❌ 访问注册页面失败: {response.status_code}")
    
    except Exception as e:
        print(f"❌ 访问注册页面失败: {e}")
    
    # 检查3: 需要JavaScript执行
    print("\n🔍 检查3: 需要JavaScript执行")
    print("-" * 40)
    
    print("可能需要的JavaScript:")
    print("1. 生成动态token")
    print("2. 加密请求数据")
    print("3. 处理验证码逻辑")
    print("4. 反爬虫检测")
    
    # 检查4: 尝试使用Selenium
    print("\n🔍 检查4: 尝试使用Selenium")
    print("-" * 40)
    
    try:
        from selenium import webdriver
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC
        
        print("✅ Selenium可用")
        
        # 创建Chrome驱动
        options = webdriver.ChromeOptions()
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        options.add_argument('--disable-blink-features=AutomationControlled')
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option('useAutomationExtension', False)
        
        driver = webdriver.Chrome(options=options)
        
        try:
            print("🔄 使用Selenium访问Grok...")
            driver.get("https://accounts.x.ai/sign-up")
            
            # 等待页面加载
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.TAG_NAME, "body"))
            )
            
            print("✅ Selenium成功访问注册页面")
            
            # 查找邮箱输入框
            try:
                email_input = WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.NAME, "email"))
                )
                print("✅ 找到邮箱输入框")
                
                # 输入临时邮箱
                mailbox = create_mailbox("guerrillamail_api", {})
                email_account = mailbox.get_email()
                email = email_account.email
                
                email_input.send_keys(email)
                print(f"✅ 输入邮箱: {email}")
                
                # 查找发送按钮
                send_button = WebDriverWait(driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[contains(text(), 'Send') or contains(text(), 'Continue') or contains(text(), 'Next')]"))
                )
                print("✅ 找到发送按钮")
                
                # 点击发送按钮
                send_button.click()
                print("✅ 点击发送按钮")
                
                # 等待邮件
                time.sleep(15)
                
                current_ids = mailbox.get_current_ids(email_account)
                print(f"Selenium邮件数: {len(current_ids)}")
                
                if len(current_ids) > 0:
                    print("✅ Selenium收到邮件!")
                    
                    mail_id = list(current_ids)[0]
                    
                    for provider_name, provider_obj in mailbox.providers:
                        if 'guerrillamail' in provider_name.lower():
                            if hasattr(provider_obj, '_fetch_mail_body'):
                                try:
                                    content = provider_obj._fetch_mail_body(int(mail_id))
                                    print(f"Selenium邮件内容: {content[:200]}...")
                                    
                                    if 'grok' in content.lower() or 'verification' in content.lower():
                                        print("✅ Selenium收到Grok验证码邮件!")
                                        
                                        import re
                                        match = re.search(r'\b(\d{6})\b', content)
                                        if match:
                                            code = match.group(1)
                                            print(f"✅ Selenium找到验证码: {code}")
                                            print("🎉 使用Selenium成功!")
                                            
                                            return True
                                    else:
                                        print("❌ Selenium仍然是欢迎邮件")
                                
                                except Exception as e:
                                    print(f"❌ Selenium读取邮件失败: {e}")
                            
                            break
                else:
                    print("❌ Selenium没有收到邮件")
                
            except Exception as e:
                print(f"❌ Selenium操作失败: {e}")
        
        finally:
            driver.quit()
    
    except ImportError:
        print("❌ Selenium不可用")
    except Exception as e:
        print(f"❌ Selenium测试失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 检查浏览器要求")
    print("=" * 80)
    
    success = check_browser_requirements()
    
    if success:
        print("\n🎉 找到了解决方案!")
        return 0
    else:
        print("\n📊 检查结果:")
        print("❌ 简单HTTP请求无法模拟浏览器行为")
        print("❌ 需要完整的浏览器环境")
        print("❌ 可能需要JavaScript执行")
        print("❌ 可能需要复杂的反爬虫绕过")
        
        print("\n💡 最终解决方案:")
        print("1. 使用Selenium等浏览器自动化工具")
        print("2. 或者使用playwright等更高级的工具")
        print("3. 完全模拟浏览器的行为")
        return 1


if __name__ == "__main__":
    sys.exit(main())
