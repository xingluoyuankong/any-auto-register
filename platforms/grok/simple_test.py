#!/usr/bin/env python3
"""
简单测试Grok假验证码 - 避免复杂初始化
"""

import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def simple_test():
    """简单测试假验证码"""
    print('🎯 简单测试Grok假验证码')
    print('=' * 40)
    
    try:
        # 直接导入，避免复杂初始化
        from core_fixed import GrokRegister
        
        print('1. 创建GrokRegister实例...')
        grok = GrokRegister()
        print('✅ 实例创建成功')
        
        email = 'test.real.email.2026@gmail.com'
        
        print('2. 发送OTP...')
        result1 = grok.step1_send_otp_fixed(email)
        print(f'发送结果: {result1}')
        
        if result1:
            print('3. 测试假验证码123456...')
            result2 = grok.step2_verify_otp_fixed(email, '123456')
            print(f'假验证码结果: {result2}')
            
            if result2:
                print('❌ 假验证码成功 - 系统有漏洞!')
            else:
                print('✅ 假验证码失败 - 系统正常!')
        else:
            print('❌ OTP发送失败')
            
    except Exception as e:
        print(f'❌ 错误: {str(e)}')
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    simple_test()
