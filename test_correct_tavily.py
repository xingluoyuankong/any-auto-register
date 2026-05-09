#!/usr/bin/env python3
"""
测试正确版Tavily注册流程
基于深度Auth0分析，模拟真实的浏览器行为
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
from platforms.tavily.core_correct import TavilyRegisterCorrect


def test_correct_tavily():
    """测试正确版Tavily注册流程"""
    print("🚀 测试正确版Tavily注册流程")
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
        
        # 2. 初始化正确版Tavily注册器
        print("🎯 初始化正确版Tavily注册器...")
        tavily = TavilyRegisterCorrect(executor, captcha_solver, print)
        
        # 3. 执行注册流程到邮箱提交
        print("🔄 开始执行正确版Tavily注册流程...")
        
        result = tavily.register_complete_flow(email)
        
        if result['success']:
            if result['step'] == 'waiting_for_otp':
                print("✅ 邮箱提交成功，等待OTP验证码...")
                
                # 等待OTP
                print("⏳ 等待OTP验证码...")
                time.sleep(10)
                
                # 尝试获取OTP
                try:
                    otp = mailbox.wait_for_code(email_account, keyword="tavily", timeout=120)
                    print(f"✅ 获取OTP成功: {otp}")
                    
                    # 继续注册流程
                    print("🔄 继续注册流程...")
                    final_result = tavily.continue_registration_with_otp(email, otp)
                    
                    if final_result['success']:
                        print(f"🎉 Tavily注册完全成功!")
                        print(f"📧 邮箱: {final_result['email']}")
                        print(f"🔑 API密钥: {final_result['api_key']}")
                        print(f"🔐 密码: {final_result['password']}")
                        
                        # 保存成功结果
                        success_data = {
                            'platform': 'tavily',
                            'email': final_result['email'],
                            'password': final_result['password'],
                            'api_key': final_result['api_key'],
                            'timestamp': datetime.now().isoformat(),
                            'version': 'correct',
                            'method': 'auth0_flow_analysis'
                        }
                        
                        with open(f"tavily_correct_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                            json.dump(success_data, f, indent=2)
                        
                        return True
                    else:
                        print(f"❌ 继续注册失败: {final_result['error']}")
                        return False
                        
                except Exception as e:
                    print(f"❌ OTP获取失败: {e}")
                    
                    # 尝试手动检查邮件
                    print("📧 尝试手动检查邮件...")
                    try:
                        current_ids = mailbox.get_current_ids(email_account)
                        print(f"当前邮件数: {len(current_ids)}")
                        
                        if len(current_ids) > 0:
                            for mail_id in current_ids[:3]:
                                try:
                                    content = mailbox.get_mail_content(email_account, mail_id)
                                    print(f"邮件 {mail_id}:")
                                    print(f"  主题: {content.get('subject', 'N/A')}")
                                    print(f"  发件人: {content.get('from', 'N/A')}")
                                    print(f"  内容预览: {content.get('body', '')[:200]}...")
                                    
                                    # 在邮件中查找验证码
                                    import re
                                    otp_patterns = [
                                        r'\b(\d{4,8})\b',
                                        r'code[:\s]+(\d{4,8})',
                                        r'verification[:\s]+(\d{4,8})',
                                        r'tavily[:\s]+(\d{4,8})',
                                    ]
                                    
                                    for pattern in otp_patterns:
                                        match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                                        if match:
                                            otp = match.group(1)
                                            print(f"✅ 在邮件中找到OTP: {otp}")
                                            
                                            # 使用找到的OTP继续注册
                                            final_result = tavily.continue_registration_with_otp(email, otp)
                                            if final_result['success']:
                                                print(f"🎉 Tavily注册成功!")
                                                print(f"📧 邮箱: {final_result['email']}")
                                                print(f"🔑 API密钥: {final_result['api_key']}")
                                                return True
                                            
                                except Exception as e:
                                    print(f"  读取邮件失败: {e}")
                                    
                    except Exception as e:
                        print(f"手动检查邮件失败: {e}")
                    
                    return False
            else:
                print(f"❌ 未知步骤: {result.get('step', 'unknown')}")
                return False
        else:
            print(f"❌ 注册流程失败: {result['error']}")
            return False
            
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 正确版Tavily注册测试器")
    print("=" * 60)
    print("基于深度Auth0流程分析，模拟真实浏览器行为")
    print("=" * 60)
    
    success = test_correct_tavily()
    
    if success:
        print("\n🎉 正确版Tavily注册测试成功!")
        print("✅ Auth0流程分析问题已解决")
        print("✅ 真实浏览器行为模拟成功")
        print("✅ 完整注册流程已跑通")
        return 0
    else:
        print("\n⚠️ 正确版Tavily注册测试失败")
        print("🔧 需要进一步调试Auth0流程")
        return 1


if __name__ == "__main__":
    sys.exit(main())
