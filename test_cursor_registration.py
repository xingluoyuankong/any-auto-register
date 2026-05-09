#!/usr/bin/env python3
"""
测试Cursor平台注册
验证我们的技术框架在真正可注册平台上的效果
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
from platforms.cursor.core import CursorRegister


def test_cursor_registration():
    """测试Cursor注册流程"""
    print("🚀 测试Cursor平台注册流程")
    print("=" * 60)
    print("✅ 基于快速检查，Cursor有注册功能")
    print("✅ 验证我们的技术框架")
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
        
        # 2. 初始化Cursor注册器
        print("🎯 初始化Cursor注册器...")
        cursor = CursorRegister(log_fn=print)
        
        # 3. 执行Cursor注册流程
        print("🔄 开始执行Cursor注册流程...")
        
        # Step 1: 获取会话
        print("Step 1: 获取会话...")
        try:
            state_encoded, state_cookie_name = cursor.step1_get_session()
            print(f"✅ 会话获取成功: {state_encoded[:30]}...")
        except Exception as e:
            print(f"❌ 会话获取失败: {e}")
            return False
        
        # Step 2: 提交邮箱
        print("Step 2: 提交邮箱...")
        try:
            cursor.step2_submit_email(email, state_encoded)
            print(f"✅ 邮箱提交成功")
        except Exception as e:
            print(f"❌ 邮箱提交失败: {e}")
            return False
        
        # Step 2: 等待并提交验证码
        print("Step 2: 等待验证码...")
        
        # 等待邮件到达
        print("⏳ 等待邮件到达...")
        time.sleep(10)
        
        # 尝试获取验证码
        try:
            code = mailbox.wait_for_code(email_account, keyword="cursor", timeout=60)
            print(f"✅ 获取验证码成功: {code}")
            
            # 提交验证码
            print("Step 4: 提交验证码...")
            auth_code = cursor.step4_submit_otp(code, email, state_encoded)
            print(f"✅ 验证码提交成功: {auth_code}")
            
            # Step 5: 获取令牌
            print("Step 5: 获取访问令牌...")
            access_token = cursor.step5_get_token(auth_code, state_encoded)
            print(f"✅ 访问令牌: {access_token}")
            
            if access_token:
                print(f"🎉 Cursor注册成功!")
                print(f"📧 邮箱: {email}")
                print(f" 访问令牌: {access_token}")
                
                # 保存成功结果
                result = {
                    'platform': 'cursor',
                    'email': email,
                    'access_token': access_token,
                    'timestamp': datetime.now().isoformat(),
                    'version': 'initial',
                    'method': 'direct_protocol'
                }
                
                with open(f"cursor_success_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w') as f:
                    json.dump(result, f, indent=2)
                
                return True
            else:
                print("❌ Cursor注册失败: 未获取到访问令牌")
                return False
                
        except Exception as e:
            print(f"❌ 验证码处理失败: {e}")
            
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
                            code_patterns = [
                                r'\b(\d{4,8})\b',
                                r'code[:\s]+(\d{4,8})',
                                r'verification[:\s]+(\d{4,8})',
                                r'cursor[:\s]+(\d{4,8})',
                                r'magic[:\s]+(\d{4,8})',
                            ]
                            
                            for pattern in code_patterns:
                                match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                                if match:
                                    code = match.group(1)
                                    print(f"✅ 在邮件中找到验证码: {code}")
                                    
                                    # 使用找到的验证码继续注册
                                    try:
                                        auth_code = cursor.step4_submit_otp(code, email, state_encoded)
                                        access_token = cursor.step5_get_token(auth_code, state_encoded)
                                        
                                        if access_token:
                                            print(f"🎉 Cursor注册成功!")
                                            print(f"📧 邮箱: {email}")
                                            print(f"🔑 访问令牌: {access_token}")
                                            return True
                                            
                                    except Exception as e:
                                        print(f"  使用验证码注册失败: {e}")
                                    
                        except Exception as e:
                            print(f"  读取邮件失败: {e}")
                            
            except Exception as e:
                print(f"手动检查邮件失败: {e}")
            
            return False
        
    except Exception as e:
        print(f"❌ Cursor注册测试异常: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def main():
    """主函数"""
    print("🎯 Cursor注册测试器")
    print("=" * 60)
    
    success = test_cursor_registration()
    
    if success:
        print("\n🎉 Cursor注册测试成功!")
        print("✅ 找到了真正可注册的平台")
        print("✅ 我们的技术框架完全有效")
        print("✅ 可以成功跑通注册流程")
        return 0
    else:
        print("\n⚠️ Cursor注册测试失败")
        print("🔧 需要进一步调试Cursor流程")
        return 1


if __name__ == "__main__":
    sys.exit(main())
