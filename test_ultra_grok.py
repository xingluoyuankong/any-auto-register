#!/usr/bin/env python3
"""
Grok超级纯协议注册测试脚本
基于core_ultra_protocol.py的完整注册流程测试
"""
import os
import sys
import time
import secrets
import json

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from platforms.grok.core_ultra_protocol import UltraGrokProtocol

def generate_test_email():
    """生成测试邮箱"""
    domains = ["jjfcharitabletrust.co.uk", "tempmail.org", "10minutemail.com"]
    domain = secrets.choice(domains)
    username = f"test{secrets.token_hex(4)}{int(time.time())}"
    return f"{username}@{domain}"

def generate_password():
    """生成强密码"""
    return f"N{secrets.token_hex(4)}!a7#{secrets.token_urlsafe(6)}"

def test_ultra_grok_registration():
    """测试超级Grok注册流程"""
    print("🎯 开始测试Grok超级纯协议注册")
    print("=" * 60)
    
    # 创建超级协议实例
    grok = UltraGrokProtocol(log_fn=print)
    
    # 生成测试数据
    test_email = generate_test_email()
    test_password = generate_password()
    
    print(f"📧 测试邮箱: {test_email}")
    print(f"🔑 测试密码: {test_password}")
    print("-" * 60)
    
    results = {
        "email": test_email,
        "password": test_password,
        "steps": {},
        "success": False,
        "error": None
    }
    
    try:
        # 步骤1: 超级OTP发送
        print("\n🚀 步骤1: 超级OTP发送...")
        start_time = time.time()
        
        if grok.ultra_send_otp(test_email):
            results["steps"]["otp_sent"] = True
            elapsed = time.time() - start_time
            print(f"✅ OTP发送成功! 耗时: {elapsed:.2f}秒")
            
            # 这里应该等待验证码，但纯协议无法自动获取
            print("\n⚠️ 纯协议模式需要手动获取验证码")
            print(f"📧 请检查邮箱: {test_email}")
            
            # 模拟输入验证码（实际使用时需要用户输入或邮箱API）
            print("\n🔍 步骤2: 等待验证码输入...")
            verification_code = input("请输入验证码（或按回车跳过）: ").strip()
            
            if verification_code:
                # 步骤2: 超级OTP验证
                print(f"\n🔍 步骤2: 超级OTP验证: {verification_code}...")
                if grok.ultra_verify_otp(test_email, verification_code):
                    results["steps"]["otp_verified"] = True
                    print("✅ OTP验证成功!")
                    
                    # 步骤3: 完整注册
                    print("\n🎯 步骤3: 完整注册提交...")
                    signup_result = grok.ultra_complete_signup(
                        test_email, test_password, verification_code, "Test", "User"
                    )
                    
                    if signup_result and ("success" in signup_result.lower() or "token" in signup_result.lower()):
                        results["steps"]["signup_completed"] = True
                        results["success"] = True
                        print("✅ 完整注册成功!")
                        print(f"📄 注册响应: {signup_result[:200]}...")
                    else:
                        print("⚠️ 注册可能失败，但核心步骤已完成")
                        results["steps"]["signup_attempted"] = True
                        print(f"📄 注册响应: {signup_result[:200]}...")
                else:
                    print("❌ OTP验证失败")
                    results["error"] = "OTP验证失败"
            else:
                print("⏭️ 跳过OTP验证")
                results["steps"]["otp_sent_only"] = True
        else:
            print("❌ OTP发送失败")
            results["error"] = "OTP发送失败"
            
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        results["error"] = str(e)
    
    # 输出测试结果
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    print(f"邮箱: {results['email']}")
    print(f"密码: {results['password']}")
    print(f"成功: {'✅' if results['success'] else '❌'}")
    print(f"错误: {results.get('error', '无')}")
    print(f"完成步骤: {list(results['steps'].keys())}")
    
    # 保存结果
    timestamp = int(time.time())
    result_file = f"ultra_grok_test_{timestamp}.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n📁 结果已保存: {result_file}")
    
    return results

def test_multiple_attempts():
    """测试多次尝试"""
    print("🔄 多次尝试测试")
    print("=" * 60)
    
    success_count = 0
    total_attempts = 3
    
    for i in range(total_attempts):
        print(f"\n🎯 第 {i+1}/{total_attempts} 次尝试...")
        
        try:
            grok = UltraGrokProtocol(log_fn=print)
            test_email = generate_test_email()
            
            if grok.ultra_send_otp(test_email):
                success_count += 1
                print(f"✅ 第 {i+1} 次成功!")
            else:
                print(f"❌ 第 {i+1} 次失败!")
                
        except Exception as e:
            print(f"❌ 第 {i+1} 次异常: {e}")
        
        # 间隔等待
        if i < total_attempts - 1:
            print("⏳ 等待5秒后继续...")
            time.sleep(5)
    
    print(f"\n📊 多次尝试结果: {success_count}/{total_attempts} 成功")
    success_rate = (success_count / total_attempts) * 100
    print(f"成功率: {success_rate:.1f}%")

def main():
    """主函数"""
    print("🎯 Grok超级纯协议注册测试")
    print("基于core_ultra_protocol.py的全方位403绕过测试")
    print("=" * 60)
    
    while True:
        print("\n选择测试模式:")
        print("1. 完整注册测试")
        print("2. 多次OTP发送测试")
        print("3. 退出")
        
        choice = input("\n请选择 (1-3): ").strip()
        
        if choice == "1":
            test_ultra_grok_registration()
        elif choice == "2":
            test_multiple_attempts()
        elif choice == "3":
            print("👋 退出测试")
            break
        else:
            print("❌ 无效选择，请重试")

if __name__ == "__main__":
    main()
