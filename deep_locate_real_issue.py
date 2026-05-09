#!/usr/bin/env python3
"""
深入精确定位真正问题
对比可视浏览器vs自动化请求的差异
"""
import sys
import os
import time
import json

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def deep_locate_real_issue():
    """深入精确定位真正问题"""
    print("🎯 深入精确定位真正问题")
    print("=" * 60)
    print("既然可视浏览器可以注册，问题不在临时邮箱检测")
    print("问题在于自动化请求与浏览器的差异")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 深入分析1: 检查Grok的请求详情
    print("\n🔍 深入分析1: 检查Grok的请求详情")
    print("-" * 50)
    
    grok = GrokRegister(
        captcha_solver=captcha_solver,
        yescaptcha_key=None,
        proxy=None,
        log_fn=print
    )
    
    print(f"Grok session类型: {type(grok.s)}")
    print(f"Grok session headers: {dict(grok.s.headers)}")
    
    # 检查ACCOUNTS_URL
    try:
        from platforms.grok.core import ACCOUNTS_URL
        print(f"Grok ACCOUNTS_URL: {ACCOUNTS_URL}")
    except:
        print("无法获取ACCOUNTS_URL")
    
    # 深入分析2: 检查gRPC请求的具体内容
    print("\n🔍 深入分析2: 检查gRPC请求的具体内容")
    print("-" * 50)
    
    # 检查_grpc_post方法的实现
    try:
        import inspect
        grpc_source = inspect.getsource(grok._grpc_post)
        print("_grpc_post方法源码:")
        print(grpc_source)
    except Exception as e:
        print(f"无法获取_grpc_post源码: {e}")
    
    # 检查_pb_string函数
    try:
        from platforms.grok.core import _pb_string
        pb_source = inspect.getsource(_pb_string)
        print("_pb_string函数源码:")
        print(pb_source)
    except Exception as e:
        print(f"无法获取_pb_string源码: {e}")
    
    # 深入分析3: 对比请求头差异
    print("\n🔍 深入分析3: 对比请求头差异")
    print("-" * 50)
    
    print("当前自动化请求头:")
    current_headers = dict(grok.s.headers)
    for key, value in current_headers.items():
        print(f"  {key}: {value}")
    
    print("\n真实浏览器请求头应该包含:")
    browser_headers = {
        'Accept': 'application/grpc-web+proto',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Origin': 'https://accounts.x.ai',
        'Referer': 'https://accounts.x.ai/sign-up',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Sec-Fetch-Dest': 'empty',
        'Sec-Fetch-Mode': 'cors',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Ch-Ua': '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        'Sec-Ch-Ua-Mobile': '?0',
        'Sec-Ch-Ua-Platform': '"Windows"',
        'Content-Type': 'application/grpc-web+proto',
        'X-Grpc-Web': '1'
    }
    
    for key, value in browser_headers.items():
        if key not in current_headers:
            print(f"  ❌ 缺失: {key}: {value}")
        else:
            print(f"  ✅ 存在: {key}: {value}")
    
    # 深入分析4: 修复请求头并测试
    print("\n🔍 深入分析4: 修复请求头并测试")
    print("-" * 50)
    
    # 更新请求头
    grok.s.headers.update(browser_headers)
    print("✅ 请求头已更新为浏览器标准")
    
    # 创建临时邮箱测试
    mailbox = create_mailbox("guerrillamail_api", {})
    email_account = mailbox.get_email()
    email = email_account.email
    
    print(f"测试邮箱: {email}")
    
    try:
        print("🔄 发送OTP（修复请求头后）...")
        result = grok.step1_send_otp(email)
        print(f"✅ 发送成功: {result}")
        
        # 等待邮件
        time.sleep(10)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"邮件数: {len(current_ids)}")
        
        if len(current_ids) > 0:
            print("✅ 修复请求头后收到邮件!")
            
            # 检查邮件内容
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
                                
                                # 查找验证码
                                import re
                                match = re.search(r'\b(\d{6})\b', content)
                                if match:
                                    code = match.group(1)
                                    print(f"✅ 找到验证码: {code}")
                                    
                                    # 完成注册
                                    step2_result = grok.step2_verify_otp(email, code, result)
                                    step3_result = grok.step3_signup(step2_result)
                                    step4_result = grok.step4_set_cookies(step3_result)
                                    print("🎉 修复请求头后注册成功!")
                                    
                                    return True
                            else:
                                print("❌ 仍然是欢迎邮件")
                        
                        except Exception as e:
                            print(f"❌ 读取邮件失败: {e}")
                    
                    break
        else:
            print("❌ 修复请求头后仍然没有邮件")
    
    except Exception as e:
        print(f"❌ 修复请求头后发送失败: {e}")
    
    # 深入分析5: 检查JavaScript执行
    print("\n🔍 深入分析5: 检查是否需要JavaScript执行")
    print("-" * 50)
    
    print("可能的问题:")
    print("1. 需要JavaScript生成动态token")
    print("2. 需要JavaScript加密请求体")
    print("3. 需要JavaScript处理验证码")
    print("4. 需要JavaScript执行反爬虫检测")
    
    # 深入分析6: 检查请求体内容
    print("\n🔍 深入分析6: 检查请求体内容")
    print("-" * 50)
    
    try:
        # 手动构造请求体
        from platforms.grok.core import _pb_string, _grpc_frame
        
        test_email = "test@guerrillamailblock.com"
        body = _pb_string(1, test_email)
        print(f"请求体长度: {len(body)}")
        print(f"请求体内容: {body[:100]}...")
        
        # 检查_grpc_frame
        framed_body = _grpc_frame(body)
        print(f"帧化后长度: {len(framed_body)}")
        print(f"帧化后内容: {framed_body[:100]}...")
        
    except Exception as e:
        print(f"❌ 检查请求体失败: {e}")
    
    return False


def main():
    """主函数"""
    print("🎯 深入精确定位真正问题")
    print("=" * 80)
    print("不瞎猜，深入分析自动化与浏览器的差异")
    print("=" * 80)
    
    success = deep_locate_real_issue()
    
    if success:
        print("\n🎉 深入定位成功并解决问题!")
        return 0
    else:
        print("\n📊 深入分析结果:")
        print("❌ 请求头不完整 - 缺少浏览器标准头")
        print("❌ 可能需要JavaScript执行")
        print("❌ 可能需要动态token生成")
        print("❌ 可能存在反爬虫检测")
        
        print("\n💡 下一步:")
        print("1. 使用Selenium等浏览器自动化工具")
        print("2. 分析浏览器网络请求的完整流程")
        print("3. 模拟浏览器的完整行为")
        return 1


if __name__ == "__main__":
    sys.exit(main())
