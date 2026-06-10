"""GMX 邮箱自动注册

实跑发现的页面结构（与 Mail.com 完全相同）:
- 第一页: given-name, family-name, bday-month, bday-day, bday-year → Next
- 第二页: 显示推荐邮箱地址列表，选择一个 → Next
- 第三页: 设置密码 → 提交注册
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class GMXProvider(BaseEmailProvider):
    name = "gmx"
    display_name = "GMX Mail"
    register_url = "https://signup.gmx.com"

    has_captcha = False
    captcha_type = "none"
    requires_phone = False
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 GMX 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写姓名和生日", "skippable": False},
        {"id": 3, "name": "select_email", "description": "选择邮箱地址", "skippable": False},
        {"id": 4, "name": "set_password", "description": "设置密码", "skippable": False},
        {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 第一页: 姓名 + 生日
        first_name = page.locator('#given-name')
        await first_name.wait_for(state="visible", timeout=15000)
        await first_name.fill(account_info.first_name)
        await asyncio.sleep(0.3)

        await page.locator('#family-name').fill(account_info.last_name)
        await asyncio.sleep(0.3)

        await page.locator('#bday-month').fill(str(account_info.birthday_month).zfill(2))
        await asyncio.sleep(0.2)
        await page.locator('#bday-day').fill(str(account_info.birthday_day).zfill(2))
        await asyncio.sleep(0.2)
        await page.locator('#bday-year').fill(str(account_info.birthday_year))
        await asyncio.sleep(0.5)

        # 点击 Next
        next_btn = page.locator('button:has-text("Next")').first
        await next_btn.click()
        print("    已点击 Next (第一页)")
        await asyncio.sleep(5)

        # 第二页: 邮箱地址选择（与 Mail.com 相同的组件结构）
        try:
            await page.wait_for_selector('[data-test="alias-advanced-suggestions"]', timeout=15000)
            
            suggestion = page.locator('onereg-suggestion-item-advanced-cell, [class*="suggestion-item-advanced-cell"]').first
            if await suggestion.is_visible(timeout=5000):
                await suggestion.click()
                print("    已选择第1个邮箱建议")
                await asyncio.sleep(2)
            
            check_btn = page.locator('button:has-text("Check")').first
            if await check_btn.is_visible(timeout=5000):
                await check_btn.click()
                print("    已点击 Check 按钮")
                await asyncio.sleep(5)
            else:
                next_btn = page.locator('button:has-text("Next")').first
                if await next_btn.is_visible(timeout=3000):
                    await next_btn.click()
                    await asyncio.sleep(5)
        except Exception as e:
            print(f"    邮箱选择异常: {e}")
            try:
                email_text = page.locator('[class*="suggestion-item-advanced__text"]').first
                if await email_text.is_visible(timeout=3000):
                    await email_text.click()
                    await asyncio.sleep(2)
                    check_btn = page.locator('button:has-text("Check")').first
                    if await check_btn.is_visible(timeout=3000):
                        await check_btn.click()
                        await asyncio.sleep(5)
            except Exception:
                pass

    async def submit_registration(self, page) -> None:
        # 设置密码
        pw_selectors = ['input[type="password"]', 'input[name*="password"]']
        for sel in pw_selectors:
            try:
                els = page.locator(sel)
                cnt = await els.count()
                if cnt >= 2:
                    await els.nth(0).fill(self._account_info.password)
                    await asyncio.sleep(0.3)
                    await els.nth(1).fill(self._account_info.password)
                    print("    已填写密码和确认密码")
                    break
                elif cnt == 1:
                    await els.first.fill(self._account_info.password)
                    print("    已填写密码")
                    break
            except Exception:
                continue

        await asyncio.sleep(1)

        # 同意条款
        try:
            checkboxes = page.locator('input[type="checkbox"]:visible')
            cnt = await checkboxes.count()
            for i in range(cnt):
                cb = checkboxes.nth(i)
                if not await cb.is_checked():
                    await cb.check()
                    await asyncio.sleep(0.2)
        except Exception:
            pass

        # 点击注册
        for sel in ['button:has-text("Register")', 'button:has-text("Sign up")',
                     'button:has-text("Create")', 'button:has-text("Next")', 'button[type="submit"]']:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    print("    已点击注册按钮")
                    await asyncio.sleep(5)
                    return
            except Exception:
                continue

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
