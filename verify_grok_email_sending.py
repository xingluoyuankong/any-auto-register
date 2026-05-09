#!/usr/bin/env python3
"""
验证Grok是否真的发送了邮件
"""
import sys
import os
import time

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def verify_grok_email_sending():
    """验证Grok是否真的发送了邮件"""
    print("🔍 验证Grok是否真的发送了邮件")
    print("=" * 60)
    
    # 移除代理
    for var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy']:
        os.environ.pop(var, None)
    
    from platforms.grok.core import GrokRegister
    from core.base_captcha import create_captcha_solver
    from core.base_mailbox import create_mailbox
    import requests
    
    captcha_solver = create_captcha_solver("image_captcha_solver_free_api", {})
    
    # 测试多个邮箱服务
    services = [
        ("guerrillamail_api", "guerrillamailblock.com"),
        ("temp_mail_api_new", "临时邮箱"),
        ("maildrop_cc_api", "maildrop")
    ]
    
    for service_name, service_desc in services:
        print(f"\n🔄 测试 {service_name} ({service_desc})...")
        
        try:
            # 创建邮箱
            mailbox = create_mailbox(service_name, {})
            email_account = mailbox.get_email()
            email = email_account.email
            
            print(f"  邮箱: {email}")
            
            # 检查初始状态
            initial_ids = mailbox.get_current_ids(email_account)
            print(f"  初始邮件数: {len(initial_ids)}")
            
            # 创建Grok实例
            grok = GrokRegister(
                captcha_solver=captcha_solver,
                yescaptcha_key=None,
                proxy=None,
                log_fn=lambda x: None
            )
            
            # 发送OTP前检查网络连接
            print("  🔄 检查网络连接...")
            try:
                response = requests.get("https://grok.x.ai", timeout=10)
                print(f"  Grok网站状态: {response.status_code}")
            except Exception as e:
                print(f"  网络连接失败: {e}")
                continue
            
            # 发送OTP
            print("  🔄 发送OTP...")
            start_time = time.time()
            
            result = grok.step1_send_otp(email)
            
            end_time = time.time()
            duration = end_time - start_time
            
            print(f"  ✅ OTP发送成功 (耗时: {duration:.2f}秒)")
            print(f"  返回结果: {result}")
            
            # 立即检查邮件（多次）
            print("  🔄 连续检查邮件接收...")
            
            mail_received = False
            for check_count in range(12):  # 检查12次，每次5秒
                time.sleep(5)
                current_ids = mailbox.get_current_ids(email_account)
                
                print(f"  检查 {check_count+1} (等待 {(check_count+1)*5}秒): 邮件数={len(current_ids)}")
                
                if len(current_ids) != len(initial_ids):
                    print(f"  ✅ 邮件数量变化! 从 {len(initial_ids)} 变为 {len(current_ids)}")
                    mail_received = True
                    
                    # 获取新邮件
                    if len(current_ids) > 0:
                        new_mail_id = list(current_ids)[0]
                        print(f"  新邮件ID: {new_mail_id}")
                        
                        # 尝试获取内容
                        try:
                            if hasattr(mailbox, '_fetch_mail_body'):
                                content = mailbox._fetch_mail_body(int(new_mail_id))
                                print(f"  邮件内容: {content[:200]}...")
                                
                                # 检查是否是Grok邮件
                                if 'grok' in content.lower() or 'x.ai' in content.lower() or 'verification' in content.lower():
                                    print(f"  ✅ 确认是Grok邮件!")
                                    
                                    # 查找验证码
                                    import re
                                    match = re.search(r'\b(\d{6})\b', content)
                                    if match:
                                        code = match.group(1)
                                        print(f"  ✅ 找到验证码: {code}")
                                        
                                        # 完成注册验证
                                        step2_result = grok.step2_verify_otp(email, code, result)
                                        print(f"  ✅ OTP验证成功!")
                                        
                                        step3_result = grok.step3_signup(step2_result)
                                        print(f"  ✅ 注册成功!")
                                        
                                        step4_result = grok.step4_set_cookies(step3_result)
                                        print(f"  🎉 {service_name} 完全成功!")
                                        
                                        return True
                                    else:
                                        print(f"  ❌ 邮件中没有验证码")
                                else:
                                    print(f"  ❌ 不是Grok邮件")
                            else:
                                print(f"  ❌ 无法获取邮件内容")
                        except Exception as e:
                            print(f"  ❌ 获取邮件内容失败: {e}")
                    
                    break
            
            if not mail_received:
                print(f"  ❌ {service_name} 60秒内没有收到邮件")
                
                # 检查邮箱服务是否正常
                print("  🔄 检查邮箱服务状态...")
                try:
                    final_ids = mailbox.get_current_ids(email_account)
                    print(f"  最终邮件数: {len(final_ids)}")
                    
                    # 尝试手动发送测试邮件（如果支持）
                    if hasattr(mailbox, 'send_test_email'):
                        try:
                            mailbox.send_test_email(email_account)
                            time.sleep(3)
                            test_ids = mailbox.get_current_ids(email_account)
                            if len(test_ids) > len(final_ids):
                                print(f"  ✅ 邮箱服务正常（能收到测试邮件）")
                            else:
                                print(f"  ❌ 邮箱服务异常（连测试邮件都收不到）")
                        except Exception as e:
                            print(f"  ❌ 发送测试邮件失败: {e}")
                    else:
                        print(f"  ⚠️ 邮箱服务不支持测试邮件")
                
                except Exception as e:
                    print(f"  ❌ 检查邮箱状态失败: {e}")
        
        except Exception as e:
            print(f"  ❌ {service_name} 测试失败: {e}")
            import traceback
            print(f"  详细错误: {traceback.format_exc()}")
    
    return False


def main():
    """主函数"""
    print("🎯 验证Grok是否真的发送了邮件")
    print("=" * 80)
    
    success = verify_grok_email_sending()
    
    if success:
        print("\n🎉 确认Grok发送邮件并能成功注册!")
        return 0
    else:
        print("\n❌ Grok可能没有发送邮件或邮件服务有问题")
        print("💡 可能的原因:")
        print("  1. Grok检测到自动化行为，没有真正发送邮件")
        print("  2. 邮件有很长的延迟")
        print("  3. 邮箱服务被Grok屏蔽")
        print("  4. 网络环境问题")
        return 1


if __name__ == "__main__":
    sys.exit(main())
