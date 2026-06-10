"""网易 163/126/Yeah.net 邮箱自动注册

实跑发现的页面结构（三个完全相同）:
- 默认显示"手机号码快速注册"模式
- 有"普通注册"标签页（用用户名代替手机号）
- 输入框: name=phone (手机号码), name=password (密码)
- 复选框: name=agreed (同意条款)
- 按钮: "立即注册"

注意: 126 和 yeah.net 实际上可能重定向到 163.com
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class NetEase163Provider(BaseEmailProvider):
    name = "163"
    display_name = "网易 163 邮箱"
    register_url = "https://mail.163.com/register/index.htm"

    has_captcha = True
    captcha_type = "slider"
    requires_phone = True
    phone_optional = True  # 可以切换到普通注册模式

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 163 邮箱注册页面", "skippable": False},
        {"id": 2, "name": "switch_mode", "description": "切换到普通注册模式", "skippable": False},
        {"id": 3, "name": "fill_info", "description": "填写用户名和密码", "skippable": False},
        {"id": 4, "name": "captcha", "description": "滑块验证码", "skippable": True, "skip_reason": "跳过滑块验证码"},
        {"id": 5, "name": "phone_verify", "description": "手机验证", "skippable": True, "skip_reason": "需要手机号验证（跳过）"},
        {"id": 6, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 7, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="networkidle", timeout=60000)
        await asyncio.sleep(3)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 切换到"普通注册"模式
        try:
            normal_reg = page.locator('text="普通注册"').first
            if await normal_reg.is_visible(timeout=5000):
                await normal_reg.click()
                print("    已切换到普通注册模式")
                await asyncio.sleep(2)
        except Exception:
            pass

        # 填写用户名
        username_input = page.locator('input[name="phone"], input[name="username"], input[placeholder*="手机"], input[placeholder*="邮箱"]').first
        await username_input.wait_for(state="visible", timeout=10000)
        await username_input.fill(account_info.username)
        print(f"    已填写用户名: {account_info.username}")
        await asyncio.sleep(0.5)

        # 填写密码
        password_input = page.locator('input[name="password"], input[type="password"]').first
        await password_input.fill(account_info.password)
        await asyncio.sleep(0.5)

        # 勾选同意条款
        try:
            checkbox = page.locator('input[name="agreed"], input[type="checkbox"]').first
            if await checkbox.is_visible(timeout=3000) and not await checkbox.is_checked():
                await checkbox.check()
                print("    已勾选同意条款")
        except Exception:
            pass

        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        # 网易注册按钮可能是 <a> 或 <button>，文本为"立即注册"
        submit_selectors = [
            'a:has-text("立即注册")',
            'button:has-text("立即注册")',
            'a:has-text("注册")',
            'button:has-text("注册")',
            'input[value="注册"]',
            '[id*="register"]',
            '[class*="register"]',
        ]
        for sel in submit_selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    print(f"    已点击注册按钮 ({sel})")
                    await asyncio.sleep(5)
                    return
            except Exception:
                continue
        
        # 最后尝试: 通过 JS 点击
        try:
            clicked = await page.evaluate("""() => {
                const els = document.querySelectorAll('a, button, input[type="submit"]');
                for (const el of els) {
                    if (el.textContent.includes('注册') || el.value === '注册') {
                        el.click();
                        return true;
                    }
                }
                return false;
            }""")
            if clicked:
                print("    已通过 JS 点击注册按钮")
                await asyncio.sleep(5)
            else:
                raise Exception("未找到注册按钮")
        except Exception as e:
            raise Exception(f"注册按钮点击失败: {e}")

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)


class NetEase126Provider(NetEase163Provider):
    name = "126"
    display_name = "网易 126 邮箱"
    register_url = "https://mail.126.com/register/index.htm"


class NetEaseYeahProvider(NetEase163Provider):
    name = "yeah"
    display_name = "网易 Yeah.net 邮箱"
    register_url = "https://mail.yeah.net/register/index.htm"
