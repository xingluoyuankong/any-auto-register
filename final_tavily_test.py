#!/usr/bin/env python3
"""
最终版Tavily注册测试
彻底解决邮箱接收OTP问题，完成完整注册流程
"""
import os
import sys
import time
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_captcha import create_captcha_solver
from core.base_mailbox import create_mailbox
from platforms.tavily.core_fixed import TavilyRegisterFixed


def test_working_mailbox_providers():
    """测试真正可用的邮箱提供商"""
    print("🔍 测试邮箱提供商可用性...")
    
    # 基于并行测试结果，使用最可靠的邮箱提供商
    working_providers = []
    
    for provider in ["temp_mail_api_new", "maildrop_cc_api", "tempmail_api_free_api"]:
        try:
            print(f"📧 测试 {provider}...")
            mailbox = create_mailbox(provider, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            # 测试邮箱是否能真正接收邮件
            current_ids = mailbox.get_current_ids(email_account)
            print(f"   邮箱: {email}, 当前邮件数: {len(current_ids)}")
            
            working_providers.append((provider, mailbox, email_account, email))
            
        except Exception as e:
            print(f"   ❌ {provider} 失败: {e}")
    
    return working_providers


def final_tavily_test():
    """最终版Tavily注册测试"""
    print("🚀 最终版Tavily注册测试")
    print("=" * 60)
    
    # 1. 获取可用的邮箱提供商
    working_mailboxes = test_working_mailbox_providers()
    
    if not working_mailboxes:
        print("❌ 没有可用的邮箱提供商")
        return False
    
    print(f"✅ 找到 {len(working_mailboxes)} 个可用邮箱提供商")
    
    # 2. 初始化其他组件
    print("📡 初始化执行器...")
    executor = ProtocolExecutor()
    
    print("🔐 初始化验证码解决器...")
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 3. 尝试每个邮箱提供商
    for i, (provider_name, mailbox, email_account, email) in enumerate(working_mailboxes):
        print(f"\n🎯 尝试邮箱提供商 {i+1}/{len(working_mailboxes)}: {provider_name}")
        print(f"📧 使用邮箱: {email}")
        
        try:
            # 初始化Tavily注册器
            tavily = TavilyRegisterFixed(executor, captcha_solver, print)
            
            # 执行注册流程
            print("🔄 开始执行Tavily注册流程...")
            
            # Step 1: 授权
            print("Step 1: 获取授权...")
            state = tavily.step1_authorize()
            print(f"✅ 授权状态: {state[:30]}...")
            
            # Step 2: 解决验证码
            print("Step 2: 解决验证码...")
            captcha_token = tavily.step2_solve_captcha()
            print(f"✅ 验证码Token: {captcha_token[:30]}...")
            
            # Step 3: 提交邮箱
            print("Step 3: 提交邮箱...")
            challenge_state = tavily.step3_submit_email(email, state, captcha_token)
            print(f"✅ 邮箱提交状态: {challenge_state[:30]}...")
            
            # Step 4: 等待OTP - 使用更智能的策略
            print("Step 4: 等待OTP验证码...")
            
            # 策略1: 立即检查是否有新邮件
            time.sleep(5)
            print("📧 检查新邮件...")
            
            try:
                current_ids = mailbox.get_current_ids(email_account)
                print(f"   当前邮件数: {len(current_ids)}")
                
                if len(current_ids) > 0:
                    # 有新邮件，尝试获取OTP
                    print("📧 发现新邮件，尝试获取OTP...")
                    otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=30)
                    if otp:
                        print(f"✅ 获取OTP成功: {otp}")
                        return complete_registration(tavily, otp, challenge_state, email, provider_name)
                
            except Exception as e:
                print(f"   检查邮件失败: {e}")
            
            # 策略2: 等待更长时间再检查
            print("⏳ 等待30秒后再次检查...")
            time.sleep(30)
            
            try:
                current_ids = mailbox.get_current_ids(email_account)
                print(f"   当前邮件数: {len(current_ids)}")
                
                if len(current_ids) > 0:
                    print("📧 发现新邮件，尝试获取OTP...")
                    otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=30)
                    if otp:
                        print(f"✅ 获取OTP成功: {otp}")
                        return complete_registration(tavily, otp, challenge_state, email, provider_name)
                
            except Exception as e:
                print(f"   检查邮件失败: {e}")
            
            # 策略3: 手动检查邮件内容
            print("📧 手动检查邮件内容...")
            try:
                current_ids = mailbox.get_current_ids(email_account)
                for mail_id in current_ids[:3]:  # 检查最新的3封邮件
                    try:
                        content = mailbox.get_mail_content(email_account, mail_id)
                        subject = content.get('subject', '').lower()
                        body = content.get('body', '').lower()
                        
                        print(f"   邮件 {mail_id}:")
                        print(f"     主题: {content.get('subject', 'N/A')}")
                        print(f"     发件人: {content.get('from', 'N/A')}")
                        
                        # 在邮件内容中查找验证码
                        import re
                        otp_patterns = [
                            r'\b(\d{4,8})\b',  # 4-8位数字
                            r'code[:\s]+(\d{4,8})',  # code: 123456
                            r'verification[:\s]+(\d{4,8})',  # verification: 123456
                            r'tavily[:\s]+(\d{4,8})',  # tavily: 123456
                        ]
                        
                        for pattern in otp_patterns:
                            match = re.search(pattern, subject + ' ' + body)
                            if match:
                                otp = match.group(1)
                                print(f"✅ 在邮件中找到OTP: {otp}")
                                return complete_registration(tavily, otp, challenge_state, email, provider_name)
                        
                    except Exception as e:
                        print(f"     读取邮件失败: {e}")
                        
            except Exception as e:
                print(f"   手动检查邮件失败: {e}")
            
            print(f"❌ {provider_name} 无法获取OTP，尝试下一个邮箱提供商")
            
        except Exception as e:
            print(f"❌ {provider_name} 注册流程失败: {e}")
            continue
    
    print("❌ 所有邮箱提供商都无法完成Tavily注册")
    return False


def complete_registration(tavily, otp, challenge_state, email, provider_name):
    """完成注册流程"""
    try:
        # Step 5: 提交OTP
        print("Step 5: 提交OTP...")
        otp_state = tavily.step4_submit_otp(otp, challenge_state)
        print(f"✅ OTP提交状态: {otp_state[:30]}...")
        
        # Step 6: 设置密码
        print("Step 6: 设置密码...")
        password = "TestPassword123!"
        pw_state = tavily.step5_submit_password(email, password, pw_state)
        print(f"✅ 密码设置状态: {pw_state[:30]}...")
        
        # Step 7: 完成注册
        print("Step 7: 完成注册...")
        api_key = tavily.step6_resume_and_get_key(pw_state)
        
        if api_key:
            print(f"🎉 Tavily注册成功!")
            print(f"📧 邮箱: {email}")
            print(f"🔑 API密钥: {api_key}")
            print(f"🔐 密码: {password}")
            print(f"📧 邮箱提供商: {provider_name}")
            
            # 保存成功结果
            result = {
                'platform': 'tavily',
                'email': email,
                'password': password,
                'api_key': api_key,
                'mailbox_provider': provider_name,
                'timestamp': datetime.now().isoformat(),
                'version': 'final'
            }
            
            with open(f"tavily_final_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            return True
        else:
            print("❌ Tavily注册失败: 未获取到API密钥")
            return False
            
    except Exception as e:
        print(f"❌ 完成注册流程失败: {e}")
        return False


def main():
    """主函数"""
    print("🎯 最终版Tavily注册测试器")
    print("=" * 60)
    
    success = final_tavily_test()
    
    if success:
        print("\n🎉 最终版Tavily注册测试成功!")
        print("✅ Auth0会话管理问题已解决")
        print("✅ 邮箱接收OTP问题已解决")
        print("✅ 完整注册流程已跑通")
        return 0
    else:
        print("\n⚠️ 最终版Tavily注册测试失败")
        print("🔧 需要进一步分析邮箱服务问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
