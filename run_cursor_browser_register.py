#!/usr/bin/env python3
"""
Cursor 可视浏览器注册流程 - 基于现有 browser_register.py 优化
使用 any-auto-register 内置免费邮箱服务 (GPTMail/TempMail.lol)

基于:
- platforms/cursor/browser_register.py (Camoufox 浏览器注册)
- core/base_mailbox.py (GPTMail/TempMail.lol 邮箱服务)

使用方法:
    python run_cursor_browser_register.py --visual        # 可视模式
    python run_cursor_browser_register.py --headless      # 无头模式
    python run_cursor_browser_register.py --mailbox gptmail
    python run_cursor_browser_register.py --mailbox tempmail_lol
"""
import sys
import time
import argparse
from typing import Optional

sys.path.insert(0, r"E:\API获取工具\auto-register-tools\any-auto-register")

# 导入 any-auto-register 内置的免费邮箱服务
from core.base_mailbox import GptMailMailbox, TempMailLolMailbox, MailboxAccount

# 导入现有的 Cursor 浏览器注册类
from platforms.cursor.browser_register import CursorBrowserRegister


def create_free_mailbox(provider: str = "gptmail", proxy: Optional[str] = None):
    """
    创建 any-auto-register 内置的免费邮箱服务

    Args:
        provider: 邮箱服务提供商 (gptmail/tempmail_lol)
        proxy: 代理地址

    Returns:
        邮箱服务实例和账号信息
    """
    print(f"[邮箱] 创建 {provider} 临时邮箱...")

    if provider == "gptmail":
        # GPTMail - mail.chatgpt.org.uk (完全免费，稳定)
        mailbox = GptMailMailbox(proxy=proxy)
    elif provider == "tempmail_lol":
        # TempMail.lol - api.tempmail.lol/v2 (完全免费，无需注册)
        mailbox = TempMailLolMailbox(proxy=proxy)
    else:
        raise ValueError(f"不支持的邮箱服务: {provider}。请使用 gptmail 或 tempmail_lol")

    # 创建邮箱账号
    account = mailbox.get_email()
    print(f"[邮箱] ✅ 创建成功: {account.email}")

    return mailbox, account


def wait_for_cursor_code(mailbox, account: MailboxAccount, timeout: int = 120) -> Optional[str]:
    """
    等待 Cursor 验证码邮件

    Args:
        mailbox: 邮箱服务实例
        account: 邮箱账号
        timeout: 超时时间(秒)

    Returns:
        验证码或 None
    """
    print(f"[邮箱] 等待 Cursor 验证码 (超时: {timeout}s)...")

    # 获取当前邮件ID列表（用于过滤旧邮件）
    before_ids = mailbox.get_current_ids(account)
    print(f"[邮箱] 当前有 {len(before_ids)} 封旧邮件，等待新邮件...")

    try:
        # 使用邮箱服务的 wait_for_code 方法
        code = mailbox.wait_for_code(
            account=account,
            keyword="cursor",  # 关键词过滤
            timeout=timeout,
            before_ids=before_ids,
            code_pattern=r"\d{6}"  # Cursor 使用6位数字验证码
        )
        print(f"[邮箱] ✅ 获取验证码: {code}")
        return code
    except Exception as e:
        print(f"[邮箱] ❌ 等待验证码失败: {e}")
        return None


def register_cursor_browser(
    mailbox_provider: str = "gptmail",
    proxy: Optional[str] = None,
    headless: bool = False
) -> dict:
    """
    使用浏览器注册 Cursor 账号

    Args:
        mailbox_provider: 邮箱服务 (gptmail/tempmail_lol)
        proxy: 代理地址
        headless: 是否无头模式

    Returns:
        dict: {success, email, password, token, error}
    """
    print("=" * 70)
    print("Cursor 可视浏览器注册流程")
    print("=" * 70)
    print(f"[配置] 邮箱服务: {mailbox_provider}")
    print(f"[配置] 代理: {proxy or '无'}")
    print(f"[配置] 浏览器模式: {'无头' if headless else '可视'}")
    print("=" * 70)

    # Step 1: 创建免费邮箱
    try:
        mailbox, account = create_free_mailbox(mailbox_provider, proxy)
        email = account.email
    except Exception as e:
        return {"success": False, "error": f"创建邮箱失败: {e}"}

    # Step 2: 定义验证码回调函数
    def otp_callback() -> Optional[str]:
        return wait_for_cursor_code(mailbox, account, timeout=120)

    # Step 3: 使用现有的 CursorBrowserRegister 进行浏览器注册
    try:
        print("\n[注册] 启动浏览器...")
        if not headless:
            print("[提示] 浏览器窗口即将打开，请观看自动化流程")
            print("[提示] 如果遇到 Turnstile 验证，程序会自动点击")

        register = CursorBrowserRegister(
            captcha=None,  # 不使用外部验证码服务，使用内置点击
            headless=headless,
            proxy=proxy,
            otp_callback=otp_callback,
            log_fn=print
        )

        print("[注册] 开始自动化注册流程...")
        result = register.run(email=email, password="")

        return {
            "success": True,
            "email": result.get("email", email),
            "password": result.get("password", ""),
            "token": result.get("token", ""),
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="Cursor 可视浏览器注册 - 使用 any-auto-register 免费邮箱",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
可用的免费邮箱服务:
  gptmail        - GPTMail (mail.chatgpt.org.uk) - 推荐，稳定
  tempmail_lol   - TempMail.lol (api.tempmail.lol/v2) - 完全免费

使用示例:
  # 可视浏览器模式 (推荐，可以看到浏览器操作)
  python run_cursor_browser_register.py --visual

  # 无头模式 (后台运行)
  python run_cursor_browser_register.py --headless

  # 使用 TempMail.lol
  python run_cursor_browser_register.py --mailbox tempmail_lol --visual

  # 带代理
  python run_cursor_browser_register.py --visual --proxy http://127.0.0.1:7890
        """
    )

    parser.add_argument(
        "--mailbox",
        type=str,
        default="gptmail",
        choices=["gptmail", "tempmail_lol"],
        help="选择邮箱服务 (默认: gptmail)"
    )

    parser.add_argument(
        "--proxy",
        type=str,
        default=None,
        help="代理地址，如 http://127.0.0.1:7890"
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--visual",
        action="store_true",
        help="可视模式 (显示浏览器窗口，默认)"
    )
    group.add_argument(
        "--headless",
        action="store_true",
        help="无头模式 (后台运行)"
    )

    args = parser.parse_args()

    # 确定是否无头模式 (默认可视)
    headless = args.headless

    # 执行注册
    result = register_cursor_browser(
        mailbox_provider=args.mailbox,
        proxy=args.proxy,
        headless=headless
    )

    # 显示结果
    print("\n" + "=" * 70)
    if result["success"]:
        print("✅ Cursor 注册成功！")
        print(f"邮箱: {result['email']}")
        print(f"密码: {result.get('password', 'N/A')}")
        token = result.get('token', '')
        if token:
            print(f"Token: {token[:60]}...")
        print("=" * 70)

        # 保存到文件
        with open("cursor_accounts.txt", "a", encoding="utf-8") as f:
            f.write(f"{result['email']}|{result.get('password', '')}|{result.get('token', '')}\n")
        print("账号已保存到 cursor_accounts.txt")
        return 0
    else:
        print("❌ Cursor 注册失败")
        print(f"错误: {result.get('error', 'Unknown error')}")
        print("=" * 70)
        return 1


if __name__ == "__main__":
    sys.exit(main())
