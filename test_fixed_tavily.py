#!/usr/bin/env python3
"""
测试修复后的Tavily注册流程
验证Auth0会话管理和重定向处理是否正常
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


def test_fixed_tavily():
    """测试修复后的Tavily流程"""
    print("🚀 测试修复后的Tavily注册流程")
    print("=" * 60)
    
    try:
        # 1. 初始化组件
        print("📡 初始化执行器...")
        executor = ProtocolExecutor()
        
        print("🔐 初始化验证码解决器...")
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        
        print("📧 初始化邮箱服务...")
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        print(f"📧 获取邮箱: {email}")
        
        # 2. 初始化修复版Tavily注册器
        print("🎯 初始化修复版Tavily注册器...")
        tavily = TavilyRegisterFixed(executor, captcha_solver, print)
        
        # 3. 执行修复后的注册流程
        print("🔄 开始执行修复后的Tavily注册流程...")
        
        # Step 1: 授权（修复重定向处理）
        print("Step 1: 获取授权...")
        state = tavily.step1_authorize()
        print(f"✅ 授权状态: {state[:30]}...")
        
        # Step 2: 解决验证码
        print("Step 2: 解决验证码...")
        captcha_token = tavily.step2_solve_captcha()
        print(f"✅ 验证码Token: {captcha_token[:30]}...")
        
        # Step 3: 提交邮箱（修复会话管理）
        print("Step 3: 提交邮箱...")
        challenge_state = tavily.step3_submit_email(email, state, captcha_token)
        print(f"✅ 邮箱提交状态: {challenge_state[:30]}...")
        
        # Step 4: 等待并提交OTP
        print("Step 4: 等待OTP验证码...")
        
        # 等待邮件到达
        print("⏳ 等待邮件到达...")
        time.sleep(15)
        
        # 尝试获取OTP
        try:
            otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=60)
            print(f"✅ 获取OTP成功: {otp}")
            
            # 提交OTP
            print("Step 5: 提交OTP...")
            otp_state = tavily.step4_submit_otp(otp, challenge_state)
            print(f"✅ OTP提交状态: {otp_state[:30]}...")
            
            # 设置密码
            print("Step 6: 设置密码...")
            password = "TestPassword123!"
            pw_state = tavily.step5_submit_password(email, password, pw_state)
            print(f"✅ 密码设置状态: {pw_state[:30]}...")
            
            # 完成注册
            print("Step 7: 完成注册...")
            api_key = tavily.step6_resume_and_get_key(pw_state)
            
            if api_key:
                print(f"🎉 Tavily注册成功!")
                print(f"📧 邮箱: {email}")
                print(f"🔑 API密钥: {api_key}")
                print(f"🔐 密码: {password}")
                
                # 保存成功结果
                result = {
                    'platform': 'tavily',
                    'email': email,
                    'password': password,
                    'api_key': api_key,
                    'timestamp': datetime.now().isoformat(),
                    'version': 'fixed'
                }
                
                with open(f"tavily_fixed_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                    json.dump(result, f, indent=2)
                
                return True
            else:
                print("❌ Tavily注册失败: 未获取到API密钥")
                return False
                
        except Exception as e:
            print(f"❌ OTP处理失败: {e}")
            print("⚠️ 这可能意味着邮箱仍然没有收到验证码，但Step 3的会话问题已修复")
            return False
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 修复版Tavily注册测试器")
    print("=" * 60)
    
    success = test_fixed_tavily()
    
    if success:
        print("\n🎉 修复版Tavily注册测试成功!")
        print("✅ Auth0会话管理问题已解决")
        print("✅ 重定向处理已修复")
        return 0
    else:
        print("\n⚠️ 修复版Tavily注册测试失败")
        print("🔧 需要进一步调试邮箱接收问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
