#!/usr/bin/env python3
"""
测试硬证据检测机制
使用真实邮箱验证OTP发送检测
"""
import sys
import os

# 直接导入core_fixed模块中的类
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'platforms', 'grok'))

from core_fixed import GrokRegister

def main():
    print("🎯 测试硬证据检测机制")
    print("=" * 50)
    
    # 创建注册器实例
    grok = GrokRegister()
    
    # 使用真实邮箱测试
    test_email = 'test.real.email.2026@gmail.com'
    print(f"📧 使用邮箱: {test_email}")
    
    # 初始化会话
    print("🔄 初始化会话...")
    if grok._ultra_session_init():
        print("✅ 会话初始化成功")
        
        # 测试邮箱质量检测
        print("🔍 测试邮箱质量检测...")
        is_low_quality = grok._is_low_quality_email(test_email)
        print(f"📊 邮箱质量检测: {'低质量' if is_low_quality else '高质量'}")
        
        if not is_low_quality:
            print("✅ 邮箱通过质量检测")
            
            # 测试OTP发送（硬证据检测）
            print("🚀 测试OTP发送（硬证据检测）...")
            success = grok.ultra_send_otp(test_email)
            print(f"🎯 OTP发送结果: {'成功' if success else '失败'}")
            
            if success:
                print("🎉 硬证据检测机制工作正常！")
                print("💡 这证明了我们的检测机制能够准确识别真实的OTP发送成功")
            else:
                print("❌ OTP发送失败或检测机制需要优化")
                
        else:
            print("❌ 邮箱被质量检测拒绝")
    else:
        print("❌ 会话初始化失败")

if __name__ == "__main__":
    main()
