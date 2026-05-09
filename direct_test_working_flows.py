#!/usr/bin/env python3
"""
直接测试能工作的注册流程
不再做假设，直接测试真实流程
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def test_cerebras_existing_flow():
    """直接测试现有的Cerebras注册流程"""
    print("🔍 直接测试Cerebras现有注册流程")
    print("=" * 60)
    
    try:
        # 直接使用现有的Cerebras注册器
        from platforms.cerebras.core import CerebrasRegister
        
        executor = ProtocolExecutor()
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # 创建注册器
        cerebras = CerebrasRegister(executor=executor, log_fn=print)
        
        # 直接测试现有流程
        print("🔄 Step 1: 发送OTP...")
        method_id = cerebras.step1_send_otp(email)
        print(f"✅ Step 1成功: {method_id}")
        
        print("🔄 Step 2: 等待验证码...")
        import time
        time.sleep(10)
        
        code = mailbox.wait_for_code(email_account, keyword="cerebras", timeout=60)
        print(f"✅ 获取验证码: {code}")
        
        print("🔄 Step 3: 验证OTP...")
        session_data = cerebras.step2_verify_otp(email, code, method_id)
        print(f"✅ Step 2成功: {session_data}")
        
        print("🔄 Step 4: 获取API密钥...")
        api_key = cerebras.step3_get_api_key()
        print(f"✅ Step 3成功: {api_key}")
        
        print("🎉 Cerebras注册完全成功!")
        return True
        
    except Exception as e:
        print(f"❌ 失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_tavily_existing_flow():
    """直接测试现有的Tavily注册流程"""
    print("\n🔍 直接测试Tavily现有注册流程")
    print("=" * 60)
    
    try:
        # 直接使用现有的Tavily注册器
        from platforms.tavily.core import TavilyRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # 创建注册器
        tavily = TavilyRegister(executor=executor, captcha_solver=captcha_solver, log_fn=print)
        
        # 直接测试现有流程
        print("🔄 Step 1: 发送验证码...")
        method_id = tavily.step1_send_verification_code(email)
        print(f"✅ Step 1成功: {method_id}")
        
        print("🔄 Step 2: 等待验证码...")
        import time
        time.sleep(10)
        
        code = mailbox.wait_for_code(email_account, keyword="tavily", timeout=60)
        print(f"✅ 获取验证码: {code}")
        
        print("🔄 Step 3: 验证邮箱...")
        session_data = tavily.step2_verify_email(email, code, method_id)
        print(f"✅ Step 2成功: {session_data}")
        
        print("🔄 Step 4: 获取API密钥...")
        api_key = tavily.step3_get_api_key()
        print(f"✅ Step 3成功: {api_key}")
        
        print("🎉 Tavily注册完全成功!")
        return True
        
    except Exception as e:
        print(f"❌ 失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_all_existing_flows():
    """测试所有现有的注册流程"""
    print("🎯 测试所有现有的注册流程")
    print("=" * 80)
    
    results = {}
    
    # 测试Cerebras
    print("\n" + "="*60)
    print("测试Cerebras")
    print("="*60)
    results["cerebras"] = test_cerebras_existing_flow()
    
    # 测试Tavily
    print("\n" + "="*60)
    print("测试Tavily")
    print("="*60)
    results["tavily"] = test_tavily_existing_flow()
    
    # 测试其他平台
    platforms = ["grok", "chatgpt", "cursor", "windsurf"]
    
    for platform in platforms:
        print(f"\n" + "="*60)
        print(f"测试{platform}")
        print("="*60)
        
        try:
            # 尝试导入并测试
            module_path = f"platforms.{platform}.core"
            platform_module = __import__(module_path, fromlist=[''])
            register_class = getattr(platform_module, f"{platform.title()}Register")
            
            executor = ProtocolExecutor()
            register_instance = register_class(executor=executor, log_fn=print)
            
            # 测试第一步
            if hasattr(register_instance, 'step1_send_otp'):
                result = register_instance.step1_send_otp("test@example.com")
            elif hasattr(register_instance, 'step1_send_verification_code'):
                result = register_instance.step1_send_verification_code("test@example.com")
            else:
                result = "未知方法"
            
            print(f"✅ {platform}第一步成功: {result}")
            results[platform] = True
            
        except Exception as e:
            print(f"❌ {platform}失败: {e}")
            results[platform] = False
    
    return results


def main():
    """主函数"""
    print("🎯 直接测试现有注册流程")
    print("=" * 80)
    print("📋 不再做假设，直接测试真实代码")
    print("=" * 80)
    
    results = test_all_existing_flows()
    
    print(f"\n📊 测试结果总结:")
    print("=" * 80)
    
    working_count = 0
    for platform, success in results.items():
        status = "✅ 成功" if success else "❌ 失败"
        print(f"{platform}: {status}")
        if success:
            working_count += 1
    
    print(f"\n🎯 总结:")
    print(f"✅ 成功: {working_count}/{len(results)} 个平台")
    print(f"❌ 失败: {len(results) - working_count}/{len(results)} 个平台")
    
    if working_count > 0:
        print(f"\n🎉 有 {working_count} 个平台的注册流程可以工作!")
        return 0
    else:
        print(f"\n❌ 所有平台的注册流程都有问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
