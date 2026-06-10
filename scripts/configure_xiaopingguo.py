#!/usr/bin/env python3
"""
配置小苹果邮件服务 Provider
直接添加账号到数据库，无需通过 Web UI
"""

import sys
sys.path.insert(0, "E:\\API获取工具\\auto-register-tools\\any-auto-register")

from infrastructure.provider_definitions_repository import ProviderDefinitionsRepository
from infrastructure.provider_settings_repository import ProviderSettingsRepository

# 账号信息
EMAIL = "zyqtkh46064o@outlook.com"
CLIENT_ID = "9e5f94bc-e8a4-4e73-b8be-63364c29d753"
REFRESH_TOKEN = "M.C534_BL2.0.U.-CvQSKUfxMx5YCEPRLzFMPz5XI1s4EENq!UQXgWxw2AbaqRNFHHQdjdilVp1aYEYEqIs2YwwfsPquYgXvTy3ueoNVdG6cW3C!pfBzvk1sa6DaNlLKMdo6QfA8DS*oQ*IC1SH3RCuW6X3duXD4RxG3xTLLAk!r1KUimQFKGej5f2a7yc97RzZWywYMv2tzd6LDWHI50aPvyr3VHSYioHkUopV2Lnep3BlZBrrsqgilOQdelc8Aa0hUl678vGesMZ8ru6As1cXxD5ZpTPguBAKQUvqDrbSRQKsqXNGqZVhvl*Collft53lquR!nAq3GOr!b1REcy8bOyU9PERuyV5LZfxaV722RL*CQvN3nzHaEcPrB*4VsPc88jKTMkwZBhl1QRkTvhr!eXeAjIcL!moIOI4c$"

def main():
    # 先同步内置 provider 定义到数据库
    print("正在同步内置 Provider 定义...")
    defs_repo = ProviderDefinitionsRepository()
    defs_repo.ensure_seeded()
    print("✅ Provider 定义同步完成")
    
    # 保存配置
    repo = ProviderSettingsRepository()
    
    # 检查是否已存在
    existing = repo.get_by_key("mailbox", "xiaopingguo_api")
    
    item = repo.save(
        setting_id=existing.id if existing else None,
        provider_type="mailbox",
        provider_key="xiaopingguo_api",
        display_name=f"小苹果-{EMAIL.split('@')[0]}",
        auth_mode="token",
        enabled=True,
        is_default=True,  # 设为默认邮箱
        config={
            "xiaopingguo_email": EMAIL,
            "xiaopingguo_api_base": "https://apple.882263.xyz",
        },
        auth={
            "xiaopingguo_client_id": CLIENT_ID,
            "xiaopingguo_refresh_token": REFRESH_TOKEN,
            "xiaopingguo_send_password": "",
        },
        metadata={
            "note": "通过脚本自动配置",
            "service_health": {},
        },
    )
    
    print(f"\n✅ 小苹果邮件服务配置成功！")
    print(f"   ID: {item.id}")
    print(f"   邮箱: {EMAIL}")
    print(f"   显示名称: {item.display_name}")
    print(f"   默认: {'是' if item.is_default else '否'}")
    print(f"   启用: {'是' if item.enabled else '否'}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())
