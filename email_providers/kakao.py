"""Daum/Kakao 邮箱自动注册"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class KakaoProvider(BaseEmailProvider):
    name = "kakao"
    display_name = "Daum/Kakao Mail"
    register_url = "https://accounts.kakao.com/weblogin/create_account"

    has_captcha = True
    captcha_type = "custom"
    requires_phone = True
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Kakao 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写个人信息", "skippable": False},
        {"id": 3, "name": "captcha", "description": "验证码", "skippable": True, "skip_reason": "跳过验证码"},
        {"id": 4, "name": "phone_verify", "description": "韩国手机验证", "skippable": True, "skip_reason": "需要韩国手机号（跳过）"},
        {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 邮箱
        email_input = page.locator('input[name="email"], input[type="email"], input[placeholder*="이메일"]').first
        await email_input.wait_for(state="visible", timeout=15000)
        await email_input.fill(account_info.email or f"{account_info.username}@daum.net")

        # 密码
        password_inputs = page.locator('input[type="password"]')
        count = await password_inputs.count()
        if count >= 2:
            await password_inputs.nth(0).fill(account_info.password)
            await password_inputs.nth(1).fill(account_info.password)
        elif count == 1:
            await password_inputs.nth(0).fill(account_info.password)

        # 手机号
        try:
            phone_input = page.locator('input[name="phone"], input[type="tel"], input[placeholder*="전화"]').first
            if await phone_input.is_visible(timeout=5000):
                await phone_input.fill(account_info.phone or "")
        except Exception:
            pass

        # 姓名
        try:
            name_input = page.locator('input[name="name"], input[placeholder*="이름"]').first
            if await name_input.is_visible(timeout=3000):
                await name_input.fill(f"{account_info.first_name} {account_info.last_name}")
        except Exception:
            pass

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        submit_btn = page.locator('button[type="submit"], button:has-text("가입하기"), button:has-text("Register")').first
        await submit_btn.click()
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        try:
            content = await page.content()
            return any(indicator in content for indicator in ["가입완료", "success", "welcome", "완료", "회원가입"])
        except Exception:
            return False
