"""Proton Mail 邮箱自动注册

注意: Proton 页面加载较慢（大量 JS），需要较长超时时间。
注册流程:
- 套餐选择页 → 选择 Free → Continue
- 填写用户名、密码
- hCaptcha 人机验证（跳过）
- 提交注册
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class ProtonProvider(BaseEmailProvider):
    name = "proton"
    display_name = "Proton Mail"
    register_url = "https://account.proton.me/signup"

    has_captcha = True
    captcha_type = "hcaptcha"
    requires_phone = False
    phone_optional = True

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Proton Mail 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写用户名和密码", "skippable": False},
        {"id": 3, "name": "captcha", "description": "hCaptcha 人机验证", "skippable": True, "skip_reason": "跳过 hCaptcha 人机验证"},
        {"id": 4, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 5, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        # Proton 页面加载慢，用 domcontentloaded 而非 networkidle
        await page.goto(self.register_url, wait_until="domcontentloaded", timeout=90000)
        await asyncio.sleep(8)  # 等待 JS 渲染

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 等待页面渲染完成（Proton JS 重，需要更长时间）
        await asyncio.sleep(5)
        try:
            await page.wait_for_selector('input[id="username"], input[id="email"], input[type="text"]', timeout=30000)
        except Exception:
            try:
                await page.wait_for_selector('input:visible', timeout=15000)
            except Exception:
                # 最后尝试等待任意 input
                await asyncio.sleep(10)

        # 用户名 (实测: id=username, type=text)
        # Playwright is_visible() 与 JS offsetParent 不一致，用 JS 直接填写
        filled = await page.evaluate("""(username) => {
            const el = document.querySelector('input[id="username"]') || document.querySelector('input[type="text"]');
            if (el && el.offsetParent !== null) {
                el.focus();
                el.value = username;
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                return true;
            }
            return false;
        }""", account_info.username)

        if filled:
            print(f"    已填写用户名: {account_info.username}")
        else:
            # 备选: 直接用 Playwright fill（跳过 is_visible 检查）
            try:
                await page.locator('input[id="username"]').first.fill(account_info.username, timeout=5000)
                print(f"    已填写用户名 (playwright fill): {account_info.username}")
            except Exception:
                raise Exception("未找到用户名输入框")

        await asyncio.sleep(1)

        # 密码 (实测: id=password, autocomplete=new-password)
        pw_filled = await page.evaluate("""(pw) => {
            const el = document.querySelector('input[id="password"]') || document.querySelector('input[type="password"]');
            if (el) {
                el.focus();
                el.value = pw;
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                return true;
            }
            return false;
        }""", account_info.password)

        if pw_filled:
            print("    已填写密码")
        else:
            try:
                await page.locator('input[type="password"]').first.fill(account_info.password, timeout=5000)
                print("    已填写密码 (playwright fill)")
            except Exception:
                pass

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        # 同意条款
        try:
            checkbox = page.locator('input[type="checkbox"]:visible').first
            if await checkbox.is_visible(timeout=3000) and not await checkbox.is_checked():
                await checkbox.check()
        except Exception:
            pass

        # 点击注册按钮
        submit_selectors = [
            'button:has-text("Create account")', 'button:has-text("Sign up")',
            'button:has-text("Next")', 'button:has-text("Register")',
            'button[type="submit"]',
        ]
        for sel in submit_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=5000):
                    await btn.click()
                    print(f"    已点击注册按钮")
                    await asyncio.sleep(5)
                    return
            except Exception:
                continue

        raise Exception("未找到注册按钮")

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
