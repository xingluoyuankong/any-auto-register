#!/usr/bin/env python3
"""
批量导入小苹果邮件服务主邮箱
格式: 邮箱----密码----ClientID----RefreshToken
每行一个账号
"""

import sys
sys.path.insert(0, "E:\\API获取工具\\auto-register-tools\\any-auto-register")

from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
from infrastructure.provider_settings_repository import ProviderSettingsRepository

# 账号数据（每行一个账号，格式: 邮箱----密码----ClientID----RefreshToken）
ACCOUNTS_TEXT = """
zyqtkh46064o@outlook.com----tx900029----9e5f94bc-e8a4-4e73-b8be-63364c29d753----M.C534_BL2.0.U.-CvQSKUfxMx5YCEPRLzFMPz5XI1s4EENq!UQXgWxw2AbaqRNFHHQdjdilVp1aYEYEqIs2YwwfsPquYgXvTy3ueoNVdG6cW3C!pfBzvk1sa6DaNlLKMdo6QfA8DS*oQ*IC1SH3RCuW6X3duXD4RxG3xTLLAk!r1KUimQFKGej5f2a7yc97RzZWywYMv2tzd6LDWHI50aPvyr3VHSYioHkUopV2Lnep3BlZBrrsqgilOQdelc8Aa0hUl678vGesMZ8ru6As1cXxD5ZpTPguBAKQUvqDrbSRQKsqXNGqZVhvl*Collft53lquR!nAq3GOr!b1REcy8bOyU9PERuyV5LZfxaV722RL*CQvN3nzHaEcPrB*4VsPc88jKTMkwZBhl1QRkTvhr!eXeAjIcL!moIOI4c$
"""

def parse_account_line(line: str) -> dict | None:
    """解析一行账号数据"""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    
    # 支持多种分隔符: ----, ----, 制表符, 逗号
    parts = line.split("----")
    if len(parts) < 4:
        # 尝试其他分隔符
        parts = line.split("\t")
    if len(parts) < 4:
        # 尝试心蓝格式（逗号分隔）
        parts = line.split(",")
    
    if len(parts) >= 4:
        return {
            "email": parts[0].strip(),
            "password": parts[1].strip(),  # 小苹果服务可能不需要密码，但保留
            "client_id": parts[2].strip(),
            "refresh_token": parts[3].strip(),
        }
    return None

def main():
    # 先同步内置 provider 定义到数据库
    print("正在同步内置 Provider 定义...")
    defs_repo = ProviderDefinitionsRepository()
    defs_repo.ensure_seeded()
    print("✅ Provider 定义同步完成\n")
    
    repo = ProviderSettingsRepository()
    
    # 解析账号
    accounts = []
    for line in ACCOUNTS_TEXT.strip().split("\n"):
        acc = parse_account_line(line)
        if acc:
            accounts.append(acc)
    
    if not accounts:
        print("❌ 没有找到有效的账号数据")
        return 1
    
    print(f"📥 找到 {len(accounts)} 个账号，开始导入...\n")
    
    imported = 0
    for i, acc in enumerate(accounts, 1):
        email = acc["email"]
        
        # 使用统一的 provider_key
        provider_key = "xiaopingguo_api"
        
        # 生成唯一的显示名称
        display_name = f"小苹果-{email.split('@')[0]}"
        
        # 检查是否已存在相同邮箱的配置
        existing = None
        for item in repo.list_by_type("mailbox"):
            config = item.get_config()
            if config.get("xiaopingguo_email") == email:
                existing = item
                break
        
        try:
            item = repo.save(
                setting_id=existing.id if existing else None,
                provider_type="mailbox",
                provider_key=provider_key,
                display_name=display_name,
                auth_mode="token",
                enabled=True,
                is_default=(i == 1),  # 第一个设为默认
                config={
                    "xiaopingguo_email": email,
                    "xiaopingguo_api_base": "https://apple.882263.xyz",
                },
                auth={
                    "xiaopingguo_client_id": acc["client_id"],
                    "xiaopingguo_refresh_token": acc["refresh_token"],
                    "xiaopingguo_send_password": "",
                },
                metadata={
                    "note": "批量导入",
                    "service_health": {},
                },
            )
            imported += 1
            action = "更新" if existing else "新增"
            print(f"✅ [{i}/{len(accounts)}] {action}成功: {email} (ID: {item.id})")
        except Exception as e:
            print(f"❌ [{i}/{len(accounts)}] 导入失败: {email} - {e}")
    
    print(f"\n{'='*50}")
    print(f"批量导入完成: 成功 {imported}/{len(accounts)} 个")
    print(f"{'='*50}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
