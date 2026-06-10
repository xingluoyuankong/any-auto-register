"""Mail.com 邮箱自动注册

实跑发现的完整页面流程:
- 第一页: given-name, family-name, bday-month, bday-day, bday-year → Next
- 第二页: 显示推荐邮箱地址列表，选择一个 → Next
- 第三页: 设置密码 → 提交注册
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class MailComProvider(BaseEmailProvider):
    name = "mailcom"
    display_name = "Mail.com"
    register_url = "https://signup.mail.com"

    has_captcha = False
    captcha_type = "none"
    requires_phone = False
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Mail.com 注册页面", "skippable": False},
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

        # 第二页: 邮箱地址选择页面
        # 实测发现: 选项是 onereg-suggestion-item-advanced-cell 组件
        # 点击后出现 "Check" 按钮，再点 Check 进入下一步
        try:
            # 等待邮箱建议区域加载
            await page.wait_for_selector('[data-test="alias-advanced-suggestions"]', timeout=15000)
            
            # 点击第一个建议的邮箱地址
            suggestion = page.locator('onereg-suggestion-item-advanced-cell, [class*="suggestion-item-advanced-cell"]').first
            if await suggestion.is_visible(timeout=5000):
                await suggestion.click()
                print("    已选择第1个邮箱建议")
                await asyncio.sleep(2)
            
            # 点击 Check 按钮
            check_btn = page.locator('button:has-text("Check")').first
            if await check_btn.is_visible(timeout=5000):
                await check_btn.click()
                print("    已点击 Check 按钮")
                await asyncio.sleep(5)
            else:
                # 备选: 点击 Next
                next_btn = page.locator('button:has-text("Next")').first
                if await next_btn.is_visible(timeout=3000):
                    await next_btn.click()
                    print("    已点击 Next (邮箱选择页)")
                    await asyncio.sleep(5)
        except Exception as e:
            print(f"    邮箱选择异常: {e}")
            # 尝试直接点击包含 @ 的文本元素
            try:
                email_text = page.locator('[class*="suggestion-item-advanced__text"]').first
                if await email_text.is_visible(timeout=3000):
                    await email_text.click()
                    print("    已点击邮箱文本")
                    await asyncio.sleep(2)
                    check_btn = page.locator('button:has-text("Check")').first
                    if await check_btn.is_visible(timeout=3000):
                        await check_btn.click()
                        await asyncio.sleep(5)
            except Exception:
                pass

    async def submit_registration(self, page) -> None:
        # 第三页: 设置密码
        pw_selectors = ['input[type="password"]', 'input[name*="password"]', 'input[id*="password"]']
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

        # 点击注册/提交按钮
        submit_selectors = [
            'button:has-text("Register")', 'button:has-text("Sign up")',
            'button:has-text("Create")', 'button:has-text("Submit")',
            'button:has-text("Next")', 'button[type="submit"]',
        ]
        for sel in submit_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    print(f"    已点击注册按钮")
                    await asyncio.sleep(5)
                    return
            except Exception:
                continue

    async def run_registration(self, account_info: AccountInfo = None, playwright_instance=None):
        """覆盖运行方法以保存 account_info 引用"""
        self._current_account_info = account_info
        return await super().run_registration(account_info, playwright_instance)

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
