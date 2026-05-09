#!/usr/bin/env python3
"""
调试Cerebras注册流程
找出具体失败原因
"""
import os
import sys
import json
import traceback
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from platforms.cerebras.core import CerebrasRegister


def debug_cerebras_registration():
    """调试Cerebras注册流程"""
    print("🔍 调试Cerebras注册流程")
    print("=" * 60)
    
    try:
        # 1. 初始化组件
        print("📡 初始化执行器...")
        executor = ProtocolExecutor()
        
        print("📧 初始化邮箱服务...")
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        print(f"📧 使用邮箱: {email}")
        
        # 2. 初始化Cerebras注册器
        print("🎯 初始化Cerebras注册器...")
        cerebras = CerebrasRegister(executor=executor, log_fn=print)
        
        # 3. 测试Step 1: 发送OTP
        print("\n🔄 Step 1: 发送OTP...")
        try:
            method_id = cerebras.step1_send_otp(email)
            print(f"✅ Step 1成功: method_id={method_id}")
            
            # 4. 测试Step 2: 等待并验证OTP
            print("\n⏳ 等待验证码邮件...")
            import time
            time.sleep(10)
            
            try:
                code = mailbox.wait_for_code(email_account, keyword="cerebras", timeout=60)
                print(f"✅ 获取验证码成功: {code}")
                
                print("\n🔄 Step 2: 验证OTP...")
                session_data = cerebras.step2_verify_otp(email, code, method_id)
                print(f"✅ Step 2成功: {session_data}")
                
                # 5. 测试Step 3: 获取API密钥
                print("\n🔄 Step 3: 获取API密钥...")
                api_key = cerebras.step3_get_api_key()
                print(f"✅ Step 3成功: api_key={api_key}")
                
                print("\n🎉 Cerebras注册完全成功!")
                return True
                
            except Exception as e:
                print(f"❌ Step 2失败: {e}")
                print(f"❌ 详细错误: {traceback.format_exc()}")
                
                # 手动检查邮件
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
                                print(f"  内容前100字符: {content.get('body', '')[:100]}")
                                
                                # 查找验证码
                                import re
                                code_patterns = [
                                    r'\b(\d{6})\b',
                                    r'code[:\s]+(\d{6})',
                                    r'verification[:\s]+(\d{6})',
                                    r'cerebras[:\s]+(\d{6})',
                                ]
                                
                                for pattern in code_patterns:
                                    match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                                    if match:
                                        code = match.group(1)
                                        print(f"✅ 在邮件中找到验证码: {code}")
                                        
                                        # 使用找到的验证码继续
                                        session_data = cerebras.step2_verify_otp(email, code, method_id)
                                        print(f"✅ Step 2成功: {session_data}")
                                        
                                        api_key = cerebras.step3_get_api_key()
                                        print(f"✅ Step 3成功: api_key={api_key}")
                                        
                                        print(f"🎉 Cerebras注册成功!")
                                        return True
                                
                            except Exception as e:
                                print(f"  读取邮件失败: {e}")
                                
                    else:
                        print("❌ 没有收到任何邮件")
                        
                except Exception as e:
                    print(f"手动检查邮件失败: {e}")
                
                return False
                
        except Exception as e:
            print(f"❌ Step 1失败: {e}")
            print(f"❌ 详细错误: {traceback.format_exc()}")
            return False
        
    except Exception as e:
        print(f"❌ 调试过程异常: {e}")
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_cerebras_direct_api():
    """直接测试Cerebras API"""
    print("\n🧪 直接测试Cerebras API")
    print("=" * 60)
    
    try:
        executor = ProtocolExecutor()
        
        # 测试Stytch API
        print("🔄 测试Stytch OTP发送API...")
        
        test_email = "test@example.com"
        
        headers = {
            "content-type": "application/json",
            "authorization": "Basic public-token-live-149c2fe0-f8dc-4569-8e3e-e04161a8475e",
            "x-sdk-client": "eyJldmVudF9pZCI6IjEyMzQ1IiwiYXBwX3Nlc3Npb25faWQiOiI2Nzg5MCIsInBlcnNpc3RlbnRfaWQiOiJhYmNkZWYiLCJjbGllbnRfc2RrX3R5cGUiOiJqYXZhc2NyaXB0IiwiY2xpZW50X3Nka192ZXJzaW9uIjoiNi4wLjkifQ=="
        }
        
        data = {
            "email": test_email,
            "login_expiration_minutes": 30,
            "signup_expiration_minutes": 30,
        }
        
        r = executor.post(
            "https://web.stytch.com/sdk/v1/otps/email/login_or_create",
            headers=headers,
            data=json.dumps(data)
        )
        
        print(f"📊 响应状态: {r.status_code}")
        print(f"📊 响应头: {dict(r.headers)}")
        print(f"📊 响应内容: {r.text}")
        
        if r.status_code == 200:
            print("✅ Stytch API正常")
            return True
        else:
            print("❌ Stytch API异常")
            return False
            
    except Exception as e:
        print(f"❌ API测试异常: {e}")
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 Cerebras注册流程调试器")
    print("=" * 60)
    
    success1 = debug_cerebras_registration()
    success2 = test_cerebras_direct_api()
    
    if success1:
        print("\n🎉 Cerebras注册流程调试成功!")
        print("✅ 注册流程完全正常")
        return 0
    else:
        print("\n❌ Cerebras注册流程调试失败")
        if success2:
            print("✅ API正常，可能是邮箱或验证码问题")
        else:
            print("❌ API本身有问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
