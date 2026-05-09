#!/usr/bin/env python3
"""
Cursor 桌面应用可视自动登录 - 独立运行脚本
自动检测 Cursor 窗口、点击 Log In、输入邮箱、获取验证码、完成登录
"""
import os
import sys
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    parser = argparse.ArgumentParser(
        description="Cursor 桌面应用可视自动登录",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python cursor_visual_desktop_login.py --email rupert7ead07@ut.dogmrp.com
  python cursor_visual_desktop_login.py --email test@example.com --token xxx --otp-source manual
        """
    )
    
    parser.add_argument("--email", required=True, help="要登录的邮箱地址")
    parser.add_argument("--token", help="Token（用于验证，可选）")
    parser.add_argument(
        "--otp-source", 
        choices=["gptmail", "tempmail", "manual"],
        default="gptmail",
        help="验证码来源 (默认: gptmail)"
    )
    parser.add_argument("--visual", action="store_true", help="可视化模式（显示自动化过程）")
    
    args = parser.parse_args()
    
    print("=" * 70)
    print("Cursor 桌面应用可视自动登录")
    print("=" * 70)
    print(f"邮箱: {args.email}")
    print(f"验证码来源: {args.otp_source}")
    print()
    
    # 创建验证码回调
    otp_callback = None
    
    if args.otp_source == "gptmail":
        try:
            from core.base_mailbox import GptMailMailbox
            
            def get_gptmail_otp():
                print("[验证码] 从 GPTMail 获取验证码...")
                mailbox = GptMailMailbox()
                
                # 尝试获取邮箱
                account = mailbox.get_email()
                if account.email != args.email:
                    print(f"⚠️ 警告: GPTMail 邮箱 ({account.email}) 与目标邮箱不匹配")
                    print(f"   将尝试等待验证码发送到此邮箱...")
                
                code = mailbox.wait_for_code(
                    sender_contains="cursor",
                    subject_contains="verification",
                    timeout=120
                )
                
                if code:
                    print(f"[验证码] 获取成功: {code}")
                else:
                    print("[验证码] 获取失败")
                return code
            
            otp_callback = get_gptmail_otp
            
        except Exception as e:
            print(f"⚠️ 无法初始化 GPTMail: {e}")
            print("   请确保已安装依赖: pip install curl_cffi")
            otp_callback = None
    
    elif args.otp_source == "tempmail":
        try:
            from core.base_mailbox import TempMailLolMailbox
            
            def get_tempmail_otp():
                print("[验证码] 从 TempMail.lol 获取验证码...")
                mailbox = TempMailLolMailbox()
                
                # TempMail 需要重新创建邮箱
                account = mailbox.get_email()
                if account.email != args.email:
                    print(f"⚠️ 警告: TempMail 邮箱 ({account.email}) 与目标邮箱不匹配")
                    return None
                
                code = mailbox.wait_for_code(
                    sender_contains="cursor",
                    subject_contains="verification",
                    timeout=120
                )
                
                if code:
                    print(f"[验证码] 获取成功: {code}")
                return code
            
            otp_callback = get_tempmail_otp
            
        except Exception as e:
            print(f"⚠️ 无法初始化 TempMail: {e}")
            otp_callback = None
    
    elif args.otp_source == "manual":
        def get_manual_otp():
            print("[验证码] 请输入收到的验证码: ")
            code = input().strip()
            return code if code else None
        
        otp_callback = get_manual_otp
    
    # 如果没有验证码回调，提示用户
    if not otp_callback:
        print("⚠️ 没有配置验证码获取方式，请在发送验证码后手动输入")
        def manual_wait():
            print("[验证码] 请在收到验证码后输入 (或留空跳过): ")
            code = input().strip()
            return code if code else None
        otp_callback = manual_wait
    
    # 导入并运行桌面自动化
    try:
        from platforms.cursor.desktop_automation import CursorDesktopAutomation
        
        automation = CursorDesktopAutomation(
            email=args.email,
            otp_callback=otp_callback,
            log_fn=print
        )
        
        print("\n开始桌面自动化登录流程...")
        print("请确保 Cursor 登录窗口可见\n")
        
        result = automation.run_auto_login()
        
        print("\n" + "=" * 70)
        if result["success"]:
            print("✅ 自动登录成功！")
            print(f"邮箱: {args.email}")
            if args.token:
                print(f"Token: {args.token[:20]}...")
        else:
            print("❌ 自动登录失败")
            print(f"错误: {result.get('error', '未知错误')}")
        print("=" * 70)
        
    except ImportError as e:
        print(f"\n❌ 缺少依赖库: {e}")
        print("请安装依赖:")
        print("  pip install pyautogui pywin32")
        print("  pip install pywinauto")
        sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ 运行失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
