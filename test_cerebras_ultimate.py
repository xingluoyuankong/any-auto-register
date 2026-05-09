#!/usr/bin/env python3
"""
测试终极修复版Cerebras注册流程
解决App Bundle ID注册问题
"""
import os
import sys
import time
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from platforms.cerebras.core_ultimate import CerebrasRegisterUltimate


def test_cerebras_ultimate():
    """测试终极修复版Cerebras注册流程"""
    print("🚀 测试终极修复版Cerebras注册流程")
    print("=" * 60)
    print("✅ 尝试多个App Bundle ID")
    print("✅ 绕过SDK验证机制")
    print("=" * 60)
    
    try:
        # 1. 初始化组件
        print("📡 初始化执行器...")
        executor = ProtocolExecutor()
        
        print("📧 初始化邮箱服务...")
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        print(f"📧 获取邮箱: {email}")
        
        # 2. 初始化终极修复版Cerebras注册器
        print("🎯 初始化终极修复版Cerebras注册器...")
        cerebras = CerebrasRegisterUltimate(executor=executor, log_fn=print)
        
        # 3. 执行Cerebras注册流程
        print("🔄 开始执行终极修复版Cerebras注册流程...")
        
        # Step 1: 发送OTP
        print("Step 1: 发送OTP验证码...")
        method_id = cerebras.step1_send_otp(email)
        print(f"✅ OTP发送成功，method_id: {method_id[:20]}...")
        
        # Step 2: 等待并验证OTP
        print("Step 2: 等待OTP验证码...")
        
        # 等待邮件到达
        print("⏳ 等待邮件到达...")
        time.sleep(10)
        
        # 尝试获取OTP
        try:
            otp = mailbox.wait_for_code(email_account, keyword="cerebras", timeout=60)
            print(f"✅ 获取OTP成功: {otp}")
            
            # 验证OTP
            print("Step 3: 验证OTP...")
            session_info = cerebras.step2_verify_otp(email, otp, method_id)
            print(f"✅ OTP验证成功")
            
            # Step 3: 获取API密钥
            print("Step 4: 获取API密钥...")
            api_key = cerebras.step3_get_api_keys(session_info)
            
            if api_key:
                print(f"🎉 Cerebras注册成功!")
                print(f"📧 邮箱: {email}")
                print(f"🔑 API密钥: {api_key}")
                
                # 保存成功结果
                result = {
                    'platform': 'cerebras',
                    'email': email,
                    'api_key': api_key,
                    'method_id': method_id,
                    'timestamp': datetime.now().isoformat(),
                    'version': 'ultimate',
                    'method': 'app_bundle_id_fix'
                }
                
                with open(f"cerebras_ultimate_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                    json.dump(result, f, indent=2)
                
                return True
            else:
                print("❌ Cerebras注册失败: 未获取到API密钥")
                return False
                
        except Exception as e:
            print(f"❌ OTP处理失败: {e}")
            
            # 尝试手动检查邮件
            print("📧 手动检查邮件...")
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
                                r'cerebras[:\s]+(\d{4,8})',
                                r'stytch[:\s]+(\d{4,8})',
                            ]
                            
                            for pattern in otp_patterns:
                                match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                                if match:
                                    otp = match.group(1)
                                    print(f"✅ 在邮件中找到OTP: {otp}")
                                    
                                    # 使用找到的OTP验证
                                    session_info = cerebras.step2_verify_otp(email, otp, method_id)
                                    api_key = cerebras.step3_get_api_keys(session_info)
                                    
                                    if api_key:
                                        print(f"🎉 Cerebras注册成功!")
                                        print(f"📧 邮箱: {email}")
                                        print(f"🔑 API密钥: {api_key}")
                                        return True
                                    
                        except Exception as e:
                            print(f"  读取邮件失败: {e}")
                            
            except Exception as e:
                print(f"手动检查邮件失败: {e}")
            
            return False
        
    except Exception as e:
        print(f"❌ Cerebras注册测试异常: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 终极修复版Cerebras注册测试器")
    print("=" * 60)
    
    success = test_cerebras_ultimate()
    
    if success:
        print("\n🎉 终极修复版Cerebras注册测试成功!")
        print("✅ Cerebras平台已跑通")
        print("✅ App Bundle ID问题已解决")
        print("✅ SDK验证机制已绕过")
        return 0
    else:
        print("\n⚠️ 终极修复版Cerebras注册测试失败")
        print("🔧 需要进一步分析Stytch SDK配置")
        return 1


if __name__ == "__main__":
    sys.exit(main())
