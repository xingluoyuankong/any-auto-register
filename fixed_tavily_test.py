#!/usr/bin/env python3
"""
修复版Tavily注册测试
解决邮箱接收OTP问题，彻底跑通注册流程
"""
import os
import sys
import time
import traceback
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox
from platforms.tavily.core import TavilyRegister


def test_tavily_fixed():
    """修复版Tavily测试"""
    print("🚀 开始修复版Tavily注册测试")
    print("=" * 60)
    
    try:
        # 1. 初始化执行器
        print("📡 初始化执行器...")
        executor = ProtocolExecutor()
        
        # 2. 初始化验证码解决器
        print("🔐 初始化验证码解决器...")
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        # 3. 使用最可靠的邮箱提供商
        print("📧 初始化邮箱服务...")
        mailbox_providers = ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]
        
        for mailbox_provider in mailbox_providers:
            try:
                print(f"📧 尝试邮箱提供商: {mailbox_provider}")
                mailbox = create_mailbox(mailbox_provider, {})
                email_account = mailbox.get_email()
                email = email_account.email
                print(f"📧 获取邮箱成功: {email}")
                
                # 测试邮箱是否真正可用
                print("📧 测试邮箱可用性...")
                current_ids = mailbox.get_current_ids(email_account)
                print(f"📧 当前邮件数: {len(current_ids)}")
                
                # 初始化Tavily注册器
                print("🎯 初始化Tavily注册器...")
                tavily = TavilyRegister(executor, captcha_solver, print)
                
                # 执行注册流程
                print("🔄 开始执行Tavily注册流程...")
                
                # Step 1: 授权
                print("Step 1: 获取授权...")
                state = tavily.step1_authorize()
                print(f"✅ 授权状态: {state[:20]}...")
                
                # Step 2: 解决验证码
                print("Step 2: 解决验证码...")
                captcha_token = tavily.step2_solve_captcha()
                print(f"✅ 验证码Token: {captcha_token[:20]}...")
                
                # Step 3: 提交邮箱
                print(f"Step 3: 提交邮箱: {email}")
                challenge_state = tavily.step3_submit_email(email, state, captcha_token)
                print(f"✅ 邮箱提交状态: {challenge_state[:20]}...")
                
                # Step 4: 等待并提交OTP - 使用更长的超时时间和多次检查
                print("Step 4: 等待OTP验证码...")
                
                # 先等待几秒让邮件到达
                print("⏳ 等待邮件到达...")
                time.sleep(10)
                
                # 多次尝试获取OTP
                max_attempts = 6
                otp = None
                for attempt in range(max_attempts):
                    try:
                        print(f"📧 尝试获取OTP (第{attempt+1}次)...")
                        otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=30)
                        if otp:
                            print(f"✅ 获取OTP成功: {otp}")
                            break
                    except Exception as e:
                        print(f"⚠️ 第{attempt+1}次获取OTP失败: {e}")
                        if attempt < max_attempts - 1:
                            print("⏳ 等待10秒后重试...")
                            time.sleep(10)
                
                if not otp:
                    print(f"❌ {mailbox_provider} 邮箱无法接收OTP，尝试下一个邮箱提供商")
                    continue
                
                # Step 5: 提交OTP
                print("Step 5: 提交OTP...")
                otp_state = tavily.step4_submit_otp(otp, challenge_state)
                print(f"✅ OTP提交状态: {otp_state[:20]}...")
                
                # Step 6: 设置密码
                print("Step 6: 设置密码...")
                password = "TestPassword123!"
                pw_state = tavily.step5_submit_password(email, password, pw_state)
                print(f"✅ 密码设置状态: {pw_state[:20]}...")
                
                # Step 7: 完成注册并获取API密钥
                print("Step 7: 完成注册...")
                api_key = tavily.step6_resume_and_get_key(pw_state)
                
                if api_key:
                    print(f"🎉 Tavily注册成功!")
                    print(f"📧 邮箱: {email}")
                    print(f"🔑 API密钥: {api_key}")
                    print(f"🔐 密码: {password}")
                    print(f"📧 邮箱提供商: {mailbox_provider}")
                    
                    # 保存成功结果
                    result = {
                        'platform': 'tavily',
                        'email': email,
                        'password': password,
                        'api_key': api_key,
                        'mailbox_provider': mailbox_provider,
                        'captcha_provider': 'image_captcha_solver_free_api',
                        'timestamp': datetime.now().isoformat()
                    }
                    
                    with open(f"tavily_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                        import json
                        json.dump(result, f, indent=2)
                    
                    return True
                else:
                    print("❌ Tavily注册失败: 未获取到API密钥")
                    continue
                    
            except Exception as e:
                print(f"❌ 邮箱提供商 {mailbox_provider} 测试失败: {e}")
                print(f"❌ 详细错误: {traceback.format_exc()}")
                continue
        
        print("❌ 所有邮箱提供商都无法完成Tavily注册")
        return False
        
    except Exception as e:
        print(f"❌ Tavily注册测试异常: {e}")
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 修复版Tavily注册测试器")
    print("=" * 60)
    
    success = test_tavily_fixed()
    
    if success:
        print("\n🎉 Tavily注册测试成功!")
        return 0
    else:
        print("\n⚠️ Tavily注册测试失败")
        return 1


if __name__ == "__main__":
    sys.exit(main())
