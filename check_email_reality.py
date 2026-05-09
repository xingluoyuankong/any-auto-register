#!/usr/bin/env python3
"""
检查邮件是否真的发送了
"""
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.executors.protocol import ProtocolExecutor
from core.base_mailbox import create_mailbox
from core.base_captcha import create_captcha_solver


def check_tavily_email_sent():
    """检查Tavily是否真的发送了邮件"""
    print("🔍 检查Tavily邮件发送情况")
    print("=" * 60)
    
    try:
        from platforms.tavily.core import TavilyRegister
        
        executor = ProtocolExecutor()
        captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        # 记录初始邮件数
        initial_ids = mailbox.get_current_ids(email_account)
        print(f"初始邮件数: {len(initial_ids)}")
        
        tavily = TavilyRegister(executor=executor, captcha=captcha_solver, log_fn=print)
        
        # 执行前3步
        print("🔄 Step 1: 获取授权...")
        state = tavily.step1_authorize()
        
        print("🔄 Step 2: 解决验证码...")
        captcha_token = tavily.step2_solve_captcha()
        
        print("🔄 Step 3: 提交邮箱...")
        session_token = tavily.step3_submit_email(email, state, captcha_token)
        
        # 立即检查邮件
        print("📧 立即检查邮件...")
        import time
        time.sleep(5)
        
        current_ids = mailbox.get_current_ids(email_account)
        print(f"当前邮件数: {len(current_ids)}")
        
        new_emails = len(current_ids) - len(initial_ids)
        print(f"新邮件数: {new_emails}")
        
        if new_emails > 0:
            print("✅ Tavily确实发送了邮件!")
            
            # 查看新邮件
            for mail_id in current_ids[:new_emails]:
                try:
                    content = mailbox.get_mail_content(email_account, mail_id)
                    print(f"邮件 {mail_id}:")
                    print(f"  主题: {content.get('subject', 'N/A')}")
                    print(f"  发件人: {content.get('from', 'N/A')}")
                    print(f"  内容: {content.get('body', '')[:200]}...")
                    
                    # 查找验证码
                    import re
                    code_patterns = [
                        r'\b(\d{6})\b',
                        r'code[:\s]+(\d{6})',
                        r'verification[:\s]+(\d{6})',
                        r'tavily[:\s]+(\d{6})',
                    ]
                    
                    for pattern in code_patterns:
                        match = re.search(pattern, content.get('subject', '') + ' ' + content.get('body', ''))
                        if match:
                            code = match.group(1)
                            print(f"  ✅ 找到验证码: {code}")
                            
                            # 使用找到的验证码完成注册
                            print("🔄 使用找到的验证码完成注册...")
                            api_key = tavily.step5_verify_email(code, session_token)
                            print(f"🎉 Tavily注册成功! API Key: {api_key}")
                            return True
                    
                except Exception as e:
                    print(f"  读取邮件失败: {e}")
        else:
            print("❌ Tavily没有发送邮件")
            
            # 尝试不同的邮箱服务
            print("🔄 尝试不同的邮箱服务...")
            other_mailboxes = ["maildrop_cc_api", "tempmail_api_free_api"]
            
            for mailbox_provider in other_mailboxes:
                try:
                    print(f"  测试 {mailbox_provider}...")
                    new_mailbox = create_mailbox(mailbox_provider, {})
                    new_email_account = new_mailbox.get_email()
                    new_email = new_email_account.email
                    
                    print(f"  使用邮箱: {new_email}")
                    
                    # 重新执行
                    new_state = tavily.step1_authorize()
                    new_captcha_token = tavily.step2_solve_captcha()
                    new_session_token = tavily.step3_submit_email(new_email, new_state, new_captcha_token)
                    
                    time.sleep(10)
                    
                    new_ids = new_mailbox.get_current_ids(new_email_account)
                    print(f"  邮件数: {len(new_ids)}")
                    
                    if len(new_ids) > 0:
                        print(f"  ✅ {mailbox_provider} 收到邮件!")
                        return True
                        
                except Exception as e:
                    print(f"  {mailbox_provider} 失败: {e}")
        
        return False
        
    except Exception as e:
        print(f"❌ 检查失败: {e}")
        import traceback
        print(f"❌ 详细错误: {traceback.format_exc()}")
        return False


def test_cerebras_without_sdk_issue():
    """测试Cerebras绕过SDK问题"""
    print("\n🔍 测试Cerebras绕过SDK问题")
    print("=" * 60)
    
    try:
        from platforms.cerebras.core import CerebrasRegister
        
        executor = ProtocolExecutor()
        mailbox = create_mailbox("temp_mail_api_new", {})
        email_account = mailbox.get_email()
        email = email_account.email
        
        print(f"📧 使用邮箱: {email}")
        
        cerebras = CerebrasRegister(executor=executor, log_fn=print)
        
        # 尝试直接调用API，看看是否有其他方式
        print("🔄 尝试直接API调用...")
        
        # 检查是否有其他方法
        import inspect
        methods = [method for method in dir(cerebras) if not method.startswith('_')]
        print(f"可用方法: {methods}")
        
        # 尝试step1看看具体错误
        try:
            method_id = cerebras.step1_send_otp(email)
            print(f"✅ 意外成功: {method_id}")
            return True
        except Exception as e:
            print(f"❌ 确认失败: {e}")
            
            # 检查是否有备用方法
            if hasattr(cerebras, 'step1_alternative'):
                try:
                    result = cerebras.step1_alternative(email)
                    print(f"✅ 备用方法成功: {result}")
                    return True
                except Exception as e2:
                    print(f"❌ 备用方法也失败: {e2}")
        
        return False
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        return False


def main():
    """主函数"""
    print("🎯 检查邮件发送真实情况")
    print("=" * 80)
    
    # 检查Tavily邮件
    tavily_email_sent = check_tavily_email_sent()
    
    # 测试Cerebras
    cerebras_works = test_cerebras_without_sdk_issue()
    
    print(f"\n📊 检查结果:")
    print("=" * 80)
    print(f"Tavily邮件发送: {'✅ 是' if tavily_email_sent else '❌ 否'}")
    print(f"Cerebras可用: {'✅ 是' if cerebras_works else '❌ 否'}")
    
    if tavily_email_sent:
        print(f"\n🎉 Tavily注册流程可以工作!")
        return 0
    elif cerebras_works:
        print(f"\n🎉 Cerebras注册流程可以工作!")
        return 0
    else:
        print(f"\n❌ 需要进一步调试")
        return 1


if __name__ == "__main__":
    sys.exit(main())
