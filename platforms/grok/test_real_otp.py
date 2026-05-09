#!/usr/bin/env python3
"""
Grok真实验证码测试脚本
证明Grok注册流程需要真实验证码，不能使用假验证码123456
"""

from core_fixed import GrokRegister
import re

def test_grok_real_otp():
    """测试Grok真实验证码获取"""
    print('🎯 测试Grok主流邮箱验证码获取')
    print('=' * 60)
    
    # 使用真实Gmail测试
    email = 'test.real.email.2026@gmail.com'
    password = 'TestPassword123!'
    given_name = 'Test'
    family_name = 'User'
    
    print(f'📧 测试邮箱: {email}')
    print('💡 请手动检查此邮箱并输入收到的验证码')
    print()
    
    try:
        grok = GrokRegister()
        
        # 步骤1: 发送OTP
        print('🚀 步骤1: 发送OTP验证码...')
        result1 = grok.step1_send_otp_fixed(email)
        print(f'OTP发送结果: {result1}')
        
        if result1:
            print('✅ OTP发送成功')
            print()
            print('📧 请检查邮箱并输入收到的6位验证码:')
            print('   - 检查收件箱')
            print('   - 检查垃圾邮件文件夹')
            print('   - 等待1-3分钟')
            print()
            
            # 手动输入验证码
            real_code = input('请输入验证码: ').strip()
            
            if real_code and len(real_code) == 6 and real_code.isdigit():
                print(f'🔢 使用验证码: {real_code}')
                
                # 步骤2: 验证OTP
                print()
                print('🔍 步骤2: 验证OTP验证码...')
                result2 = grok.step2_verify_otp_fixed(email, real_code)
                print(f'OTP验证结果: {result2}')
                
                if result2:
                    print('✅ OTP验证成功')
                    
                    # 步骤3: 完成注册
                    print()
                    print('🎯 步骤3: 完成注册...')
                    result3 = grok.step3_signup(email, password, real_code, given_name, family_name)
                    print(f'注册结果长度: {len(result3) if result3 else 0} 字符')
                    
                    if result3 and len(result3) > 1000:
                        print('🎉 注册成功！获取到完整响应')
                        
                        # 检查页面标题
                        title_match = re.search(r'<title>(.*?)</title>', result3, re.IGNORECASE)
                        if title_match:
                            title = title_match.group(1)
                            print(f'📄 页面标题: {title}')
                            
                            if 'sign in' in title.lower():
                                print('💡 页面跳转到登录界面 - 注册成功！')
                            else:
                                print('💡 页面状态需要进一步确认')
                        
                        print()
                        print('✅ 真实验证码测试完成！')
                        print('🎯 这证明了Grok注册流程需要真实验证码！')
                        return True
                    else:
                        print('❌ 注册失败')
                        return False
                else:
                    print('❌ OTP验证失败 - 验证码可能错误或已过期')
                    return False
            else:
                print('❌ 验证码格式不正确')
                return False
        else:
            print('❌ OTP发送失败')
            return False
            
    except Exception as e:
        print(f'❌ 执行过程中出现错误: {str(e)}')
        return False

def test_fake_otp_comparison():
    """对比测试假验证码123456"""
    print('\n🔍 对比测试: 假验证码123456')
    print('=' * 60)
    
    email = 'test.real.email.2026@gmail.com'
    password = 'TestPassword123!'
    given_name = 'Test'
    family_name = 'User'
    
    try:
        grok = GrokRegister()
        
        # 步骤1: 发送OTP
        print('🚀 步骤1: 发送OTP验证码...')
        result1 = grok.step1_send_otp_fixed(email)
        
        if result1:
            print('✅ OTP发送成功')
            
            # 步骤2: 使用假验证码
            print('🔍 步骤2: 使用假验证码123456...')
            result2 = grok.step2_verify_otp_fixed(email, '123456')
            print(f'假验证码验证结果: {result2}')
            
            if result2:
                print('⚠️ 假验证码验证成功 - 这说明系统有漏洞！')
                return False
            else:
                print('✅ 假验证码验证失败 - 这是正确的行为！')
                return True
        else:
            print('❌ OTP发送失败')
            return False
            
    except Exception as e:
        print(f'❌ 测试过程中出现错误: {str(e)}')
        return False

if __name__ == '__main__':
    print('🎯 Grok真实验证码测试')
    print('📌 目标: 证明Grok需要真实验证码，假验证码123456不能成功')
    print()
    
    # 测试假验证码
    fake_result = test_fake_otp_comparison()
    
    # 测试真实验证码
    print('\n' + '='*60)
    real_result = test_grok_real_otp()
    
    # 总结
    print('\n🎯 测试总结')
    print('=' * 60)
    if fake_result:
        print('✅ 假验证码测试通过 - 系统正确拒绝了假验证码')
    else:
        print('❌ 假验证码测试失败 - 系统错误接受了假验证码')
    
    if real_result:
        print('✅ 真实验证码测试通过 - 系统正确处理了真实验证码')
    else:
        print('❌ 真实验证码测试失败 - 系统无法处理真实验证码')
    
    if fake_result and real_result:
        print('\n🎉 所有测试通过！Grok注册流程需要真实验证码！')
    else:
        print('\n⚠️ 测试未完全通过，需要进一步调试')
