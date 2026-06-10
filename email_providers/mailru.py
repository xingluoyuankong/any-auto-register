"""Mail.ru 邮箱自动注册"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class MailRuProvider(BaseEmailProvider):
    name = "mailru"
    display_name = "Mail.ru"
    register_url = "https://account.mail.ru/signup"

    has_captcha = True
    captcha_type = "smartcaptcha"
    requires_phone = True
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Mail.ru 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写姓名、用户名、密码", "skippable": False},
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
        first_name_input = page.locator('input[name="fname"], input[data-test-id="first-name-input"]').first
        await first_name_input.wait_for(state="visible", timeout=15000)
        await first_name_input.fill(account_info.first_name)
        await asyncio.sleep(0.5)

        last_name_input = page.locator('input[name="lname"], input[data-test-id="last-name-input"]').first
        await last_name_input.fill(account_info.last_name)
        await asyncio.sleep(0.5)

        # 用户名
        login_input = page.locator('input[name="login"], input[data-test-id="login-input"]').first
        if await login_input.is_visible(timeout=5000):
            await login_input.fill(account_info.username)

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
            phone_input = page.locator('input[name="phone"], input[data-test-id="phone-input"], input[type="tel"]').first
            if await phone_input.is_visible(timeout=5000):
                await phone_input.fill(account_info.phone or "")
        except Exception:
            pass

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        submit_btn = page.locator('button[type="submit"], button:has-text("Register"), button:has-text("Создать"), button[data-test-id="register-submit"]').first
        await submit_btn.click()
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        try:
            url = page.url
            if "e.mail.ru" in url or "success" in url or "inbox" in url:
                return True

            content = await page.content()
            success_indicators = ["success", "account created", "welcome", "почта", "inbox"]
            return any(indicator in content.lower() for indicator in success_indicators)
        except Exception:
            return False
