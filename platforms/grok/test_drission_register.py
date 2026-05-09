"""
DrissionPage 版本实测脚本 - 使用 any-auto-register 的邮箱服务
"""
import sys
import time

# 添加项目根目录到路径
sys.path.insert(0, r'E:\API获取工具\auto-register-tools\any-auto-register')

def get_grok_mailbox_and_email(max_retries=3):
    """获取 Grok 平台的邮箱服务和邮箱地址，带重试逻辑"""
    from infrastructure.provider_settings_repository import ProviderSettingsRepository
    from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
    from core.base_mailbox import FallbackMailbox
    import time
    
    # 获取启用的邮箱 provider
    settings_repo = ProviderSettingsRepository()
    definitions_repo = ProviderDefinitionsRepository()
    
    # 获取启用的邮箱配置
    enabled_mailboxes = settings_repo.list_enabled("mailbox")
    enabled_mailbox_keys = [m.provider_key for m in enabled_mailboxes]
    print(f"启用的邮箱 providers: {enabled_mailbox_keys}")
    
    # 优先使用 GPTMail（免费用），然后是其他服务
    providers = []
    gptmail_provider = None
    other_providers = []
    
    for key in enabled_mailbox_keys:
        setting = settings_repo.get_by_key("mailbox", key)
        definition = definitions_repo.get_by_key("mailbox", key)
        if not definition:
            continue
        
        # 根据 driver_type 创建对应的 mailbox 实例
        driver_type = getattr(definition, 'driver_type', '')
        
        if driver_type == "gptmail_api":
            from core.base_mailbox import GptMailMailbox
            mailbox = GptMailMailbox()
            gptmail_provider = (key, mailbox)
            print(f"✅ 找到 GPTMail (免费用): {key}")
        elif driver_type == "tempmail_lol_api":
            from core.base_mailbox import TempMailLolMailbox
            mailbox = TempMailLolMailbox()
            other_providers.append((key, mailbox))
            print(f"✅ 添加备用 provider: {key} (TempMail.lol)")
        elif driver_type == "tempmail_web_api":
            from core.base_mailbox import TempMailWebMailbox
            mailbox = TempMailWebMailbox()
            other_providers.append((key, mailbox))
            print(f"✅ 添加备用 provider: {key} (TempMail.org)")
    
    # GPTMail 优先放第一位
    if gptmail_provider:
        providers.insert(0, gptmail_provider)
    providers.extend(other_providers)
    
    if not providers:
        raise RuntimeError("没有可用的邮箱 provider，请检查配置")
    
    # 创建 FallbackMailbox
    fallback_mailbox = FallbackMailbox(providers)
    
    # 获取邮箱地址（带重试逻辑）
    last_error = None
    for attempt in range(max_retries):
        if attempt > 0:
            wait_time = 2 ** attempt  # 指数退避: 2, 4, 8 秒
            print(f"🔄 第 {attempt+1}/{max_retries} 次尝试获取邮箱地址，等待 {wait_time} 秒...")
            time.sleep(wait_time)
        
        try:
            account = fallback_mailbox.get_email()
            print(f"✅ 获取邮箱地址: {account.email}")
            return fallback_mailbox, account
        except Exception as e:
            last_error = e
            error_msg = str(e)
            print(f"⚠️ 获取邮箱失败: {error_msg}")
            # 如果是 429 错误，继续重试
            if "429" in error_msg or "Too many requests" in error_msg:
                continue
            # 其他错误也继续尝试其他 provider
            continue
    
    # 所有重试都失败
    raise RuntimeError(f"获取邮箱地址失败（已重试 {max_retries} 次）: {last_error}")

def test_full_flow():
    print("="*60)
    print("🧪 DrissionPage 版本实测 - 使用 any-auto-register 邮箱服务")
    print("="*60)
    
    # 最多重试5次
    max_retries = 5
    
    for attempt in range(1, max_retries + 1):
        print(f"\n{'='*60}")
        print(f"🔄 第 {attempt}/{max_retries} 次尝试")
        print('='*60)
        
        try:
            # 1. 获取邮箱服务和邮箱地址
            print(f"\n[1] 获取邮箱服务...")
            mailbox, account = get_grok_mailbox_and_email()
            email = account.email
            print(f"✅ 使用邮箱: {email}")
            
            # 2. 创建 OTP callback（从所有邮件中提取验证码，包括旧邮件）
            def otp_callback():
                print("📧 等待验证码...")
                # 不传递 before_ids，允许从所有邮件（包括旧邮件）中提取验证码
                code = mailbox.wait_for_code(
                    account,
                    keyword="",  # 不限制关键词
                    timeout=120,
                    before_ids=None  # 不传递 before_ids，检查所有邮件
                )
                if code:
                    print(f"✅ 获取验证码: {code}")
                return code
            
            # 3. 创建注册器
            print(f"\n[2] 创建注册器...")
            from browser_register import GrokBrowserRegister
            
            register = GrokBrowserRegister(
                headless=False,
                otp_callback=otp_callback,
                log_fn=print
            )
            print("✅ 注册器创建成功")
            
            # 4. 运行注册流程
            print(f"\n[3] 开始运行注册流程...")
            password = "TestPass123!"  # 生成随机密码
            
            result = register.run(
                email=email,
                password=password
            )
            
            # 注册成功
            print("\n" + "="*60)
            print("🎉 注册流程完成！")
            print(f"邮箱: {result.get('email')}")
            print(f"密码: {result.get('password')}")
            print(f"SSO: {result.get('sso', '')[:50]}...")
            print(f"SSO-RW: {result.get('sso_rw', '')[:50]}...")
            print("="*60)
            
            return True
            
        except Exception as e:
            error_msg = str(e)
            print(f"\n❌ 第 {attempt} 次尝试失败: {error_msg}")
            
            # 如果是域名被拒绝，继续重试
            if "DOMAIN_REJECTED" in error_msg or "rejected" in error_msg.lower():
                if attempt < max_retries:
                    print(f"🔄 邮箱域名被拒绝，将在 3 秒后重试...")
                    import time
                    time.sleep(3)
                    continue
                else:
                    print(f"❌ 已达最大重试次数 ({max_retries})，放弃")
            else:
                # 其他错误直接抛出
                import traceback
                traceback.print_exc()
                return False
    
    return False

if __name__ == "__main__":
    success = test_full_flow()
    sys.exit(0 if success else 1)
