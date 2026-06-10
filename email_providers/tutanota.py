"""Tutanota (Tuta) 邮箱自动注册

实跑发现的页面结构:
- 第一页: 套餐选择页，有3个 radio (Revolutionary/Legend/Free)，底部有 Continue 按钮
- 第二页: 填写邮箱地址、密码
- 第三页: 同意条款、提交
"""
from __future__ import annotations
import asyncio
import random
import string
from .base_email_provider import BaseEmailProvider, AccountInfo


class TutanotaProvider(BaseEmailProvider):
    name = "tutanota"
    display_name = "Tutanota (Tuta)"
    register_url = "https://app.tuta.com/signup"

    has_captcha = False
    captcha_type = "none"
    requires_phone = False
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 Tutanota 注册页面", "skippable": False},
        {"id": 2, "name": "select_plan", "description": "选择免费套餐并点击 Continue", "skippable": False},
        {"id": 3, "name": "fill_info", "description": "填写邮箱地址和密码", "skippable": False},
        {"id": 4, "name": "submit", "description": "同意条款并提交注册", "skippable": False},
        {"id": 5, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 步骤2: 选择 Free 套餐
        # 页面有3个 radio button，Free 是第3个（index 2）
        radios = page.locator('input[type="radio"][name="BuyOptionBox"]')
        count = await radios.count()
        print(f"    找到 {count} 个套餐选项")

        if count >= 3:
            # Free 是最后一个 radio
            free_radio = radios.nth(count - 1)
            await free_radio.click()
            await asyncio.sleep(1)
            print("    已选择 Free 套餐")
        elif count > 0:
            # 如果只有部分选项，尝试点击最后一个
            await radios.nth(count - 1).click()
            await asyncio.sleep(1)

        # 点击 Continue 按钮
        continue_btn = page.locator('button:has-text("Continue")').first
        if await continue_btn.is_visible(timeout=5000):
            await continue_btn.click()
            print("    已点击 Continue")
            await asyncio.sleep(5)
        else:
            # 备选：查找包含 Continue 文本的按钮
            all_buttons = page.locator('button[type="submit"]')
            btn_count = await all_buttons.count()
            for i in range(btn_count):
                btn = all_buttons.nth(i)
                text = await btn.text_content()
                if text and "continue" in text.lower():
                    await btn.click()
                    print(f"    已点击按钮: {text.strip()}")
                    await asyncio.sleep(5)
                    break

        # 步骤3: 等待邮箱填写页面加载，填写邮箱地址
        # Tutanota 使用自定义组件，input 可能在 shadow DOM 中
        # 尝试多种选择器
        email_selectors = [
            'input[autocomplete="email"]',
            'input[type="email"]',
            'input[name="mailAddress"]',
            'input[placeholder*="email"]',
            'input[placeholder*="Email"]',
            'input[placeholder*="username"]',
            'input[data-testid]',
            # Tuta 可能使用 textarea 或自定义 input
            'textarea',
            '[contenteditable="true"]',
        ]

        email_input = None
        for selector in email_selectors:
            try:
                el = page.locator(selector).first
                if await el.is_visible(timeout=3000):
                    email_input = el
                    print(f"    找到邮箱输入框: {selector}")
                    break
            except Exception:
                continue

        if email_input is None:
            # 最后尝试：获取页面上所有可见的 input/textarea
            all_inputs = page.locator('input:visible, textarea:visible')
            input_count = await all_inputs.count()
            print(f"    页面可见输入框数量: {input_count}")
            if input_count > 0:
                email_input = all_inputs.first

        username = account_info.username or f"{''.join(random.choices(string.ascii_lowercase + string.digits, k=12))}"
        account_info.username = username

        if email_input:
            await email_input.click()
            await asyncio.sleep(0.5)
            await email_input.fill(username)
            print(f"    已填写用户名: {username}")
        else:
            raise Exception("未找到邮箱地址输入框")

        await asyncio.sleep(1)

        # 填写密码
        password_selectors = [
            'input[type="password"]',
            'input[autocomplete="new-password"]',
            'input[name*="password"]',
            'input[placeholder*="password"]',
            'input[placeholder*="Password"]',
        ]

        password_input = None
        for selector in password_selectors:
            try:
                els = page.locator(selector)
                cnt = await els.count()
                if cnt >= 2:
                    # 有密码和确认密码
                    await els.nth(0).fill(account_info.password)
                    await asyncio.sleep(0.3)
                    await els.nth(1).fill(account_info.password)
                    print(f"    已填写密码和确认密码")
                    password_input = True
                    break
                elif cnt == 1:
                    password_input = els.first
                    await password_input.fill(account_info.password)
                    print(f"    已填写密码")
                    break
            except Exception:
                continue

        if password_input is None:
            # 尝试通过可见的 input 查找
            visible_inputs = page.locator('input:visible')
            vis_count = await visible_inputs.count()
            for i in range(vis_count):
                inp = visible_inputs.nth(i)
                inp_type = await inp.get_attribute("type") or ""
                if inp_type == "password":
                    await inp.fill(account_info.password)
                    print(f"    已填写密码 (通过遍历)")
                    break

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        # 同意条款 checkbox
        try:
            checkboxes = page.locator('input[type="checkbox"]:visible')
            cb_count = await checkboxes.count()
            for i in range(cb_count):
                cb = checkboxes.nth(i)
                if not await cb.is_checked():
                    await cb.check()
                    await asyncio.sleep(0.3)
            if cb_count > 0:
                print(f"    已勾选 {cb_count} 个复选框")
        except Exception:
            pass

        # 点击注册按钮
        submit_selectors = [
            'button:has-text("Sign up")',
            'button:has-text("Register")',
            'button:has-text("Create account")',
            'button:has-text("Next")',
            'button[type="submit"]',
        ]

        for selector in submit_selectors:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    print(f"    已点击注册按钮")
                    await asyncio.sleep(5)
                    return
            except Exception:
                continue

        raise Exception("未找到注册提交按钮")

    async def verify_registration_success(self, page) -> bool:
        try:
            # 等待页面跳转或出现成功提示
            await asyncio.sleep(5)

            url = page.url
            print(f"    当前 URL: {url}")

            # 检查 URL 是否包含成功指标
            success_urls = ["login", "welcome", "success", "inbox", "mail"]
            if any(indicator in url.lower() for indicator in success_urls):
                return True

            # 检查页面内容
            content = await page.content()
            text = await page.evaluate("() => document.body.innerText")
            success_indicators = ["welcome", "success", "account created", "inbox",
                                 "your email", "congratulations", "登录", "注册成功"]
            text_lower = text.lower()
            for indicator in success_indicators:
                if indicator in text_lower:
                    print(f"    发现成功指标: {indicator}")
                    return True

            # 检查是否有错误信息
            error_indicators = ["error", "failed", "invalid", "already exists", "错误"]
            for indicator in error_indicators:
                if indicator in text_lower:
                    print(f"    发现错误指标: {indicator}")
                    return False

            print(f"    无法确定注册结果，页面文本: {text[:200]}")
            return False
        except Exception as e:
            print(f"    验证异常: {e}")
            return False
