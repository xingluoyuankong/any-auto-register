"""Zoho Mail 邮箱自动注册"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class ZohoProvider(BaseEmailProvider):
    name = "zoho"
    display_name = "Zoho Mail"
    register_url = "https://www.zoho.com/mail/signup.html"

    has_captcha = True
    captcha_type = "custom"
    requires_phone = True
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Zoho Mail 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写姓名、邮箱/手机、密码", "skippable": False},
        {"id": 3, "name": "captcha", "description": "验证码", "skippable": True, "skip_reason": "跳过验证码"},
        {"id": 4, "name": "phone_verify", "description": "手机验证", "skippable": True, "skip_reason": "需要手机号验证（跳过）"},
        {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 姓名
        first_name_input = page.locator('input[name="FNAME"], input[id*="first"], input[placeholder*="First"]').first
        await first_name_input.wait_for(state="visible", timeout=15000)
        await first_name_input.fill(account_info.first_name)
        await asyncio.sleep(0.5)

        last_name_input = page.locator('input[name="LNAME"], input[id*="last"], input[placeholder*="Last"]').first
        await last_name_input.fill(account_info.last_name)
        await asyncio.sleep(0.5)

        # 邮箱或手机号
        email_input = page.locator('input[name="USERNAME"], input[name="email"], input[id*="email"], input[type="email"]').first
        if await email_input.is_visible(timeout=5000):
            await email_input.fill(account_info.username)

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
            phone_input = page.locator('input[name="PHONE"], input[type="tel"], input[id*="phone"]').first
            if await phone_input.is_visible(timeout=3000):
                await phone_input.fill(account_info.phone or "")
        except Exception:
            pass

        # 地区
        try:
            country_select = page.locator('select[name="COUNTRY"], select[id*="country"]').first
            if await country_select.is_visible(timeout=3000):
                await country_select.select_option(account_info.country or "US")
        except Exception:
            pass

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        submit_btn = page.locator('button[type="submit"], button:has-text("Sign Up"), button:has-text("Register"), input[type="submit"]').first
        await submit_btn.click()
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        try:
            url = page.url
            if "success" in url or "mail.zoho.com" in url or "verify" in url:
                return True

            content = await page.content()
            success_indicators = ["success", "verify", "account created", "check your"]
            return any(indicator in content.lower() for indicator in success_indicators)
        except Exception:
            return False
