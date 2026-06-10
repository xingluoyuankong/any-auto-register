"""AOL 邮箱自动注册

实跑发现的页面结构:
- name=firstName id=usernamereg-firstName
- name=lastName id=usernamereg-lastName
- name=userId id=usernamereg-userId
- name=password id=usernamereg-password
- name=mm (select), name=dd, name=yyyy
- Button: "Next"
- 注意: Playwright is_visible() 与 JS offsetParent 不一致，需用 JS 填写
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class AOLProvider(BaseEmailProvider):
    name = "aol"
    display_name = "AOL Mail"
    register_url = "https://login.aol.com/account/create?specId=usernameregsimplified"

    has_captcha = False
    captcha_type = "none"
    requires_phone = False
    phone_optional = True

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 AOL 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写个人信息", "skippable": False},
        {"id": 3, "name": "phone_verify", "description": "手机验证（可选）", "skippable": True, "skip_reason": "手机号可选（跳过）"},
        {"id": 4, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 5, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 用 JS 直接填写（避免 Playwright is_visible 不一致问题）
        filled = await page.evaluate("""(data) => {
            const fields = [
                {sel: '#usernamereg-firstName', val: data.firstName},
                {sel: '#usernamereg-lastName', val: data.lastName},
                {sel: '#usernamereg-userId', val: data.username},
                {sel: '#usernamereg-password', val: data.password},
                {sel: '#usernamereg-day', val: data.day},
                {sel: '#usernamereg-year', val: data.year},
            ];
            let filled = 0;
            for (const f of fields) {
                const el = document.querySelector(f.sel);
                if (el) {
                    el.focus();
                    el.value = f.val;
                    el.dispatchEvent(new Event('input', {bubbles: true}));
                    el.dispatchEvent(new Event('change', {bubbles: true}));
                    filled++;
                }
            }
            // Month select
            const monthEl = document.querySelector('#usernamereg-month');
            if (monthEl) {
                monthEl.value = data.month;
                monthEl.dispatchEvent(new Event('change', {bubbles: true}));
                filled++;
            }
            return filled;
        }""", {
            'firstName': account_info.first_name,
            'lastName': account_info.last_name,
            'username': account_info.username,
            'password': account_info.password,
            'month': str(account_info.birthday_month),
            'day': str(account_info.birthday_day),
            'year': str(account_info.birthday_year),
        })
        print(f"    JS 填写了 {filled} 个字段")
        if filled < 4:
            raise Exception(f"只填写了 {filled} 个字段，期望至少 4 个")
        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        # 点击 Next
        try:
            await page.locator('button:has-text("Next")').first.click(timeout=10000)
            print("    已点击 Next")
        except Exception:
            # JS 点击
            await page.evaluate('()=>{const b=Array.from(document.querySelectorAll("button")).find(b=>b.textContent.includes("Next"));if(b)b.click()}')
            print("    已通过 JS 点击 Next")
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
