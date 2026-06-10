"""QQ 邮箱自动注册

实跑发现的页面结构:
- type=tel, ph=输入手机号码
- type=text, ph=短信验证码
- type=text, ph=输入昵称
- type=password, ph=输入QQ密码
- Button: "立即注册"
注意: QQ 注册强制需要手机号，无 id/name 属性
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class QQProvider(BaseEmailProvider):
    name = "qq"
    display_name = "QQ 邮箱"
    register_url = "https://ssl.zc.qq.com"

    has_captcha = True
    captcha_type = "slider"
    requires_phone = True
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开 QQ 注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写昵称和密码", "skippable": False},
        {"id": 3, "name": "captcha", "description": "滑块验证码", "skippable": True, "skip_reason": "跳过滑块验证码"},
        {"id": 4, "name": "phone_verify", "description": "手机验证", "skippable": True, "skip_reason": "需要手机号验证（跳过）"},
        {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 用 placeholder 定位（无 id/name）
        filled = await page.evaluate("""(data) => {
            const fields = [
                {ph: '输入昵称', val: data.nickname},
                {ph: '输入QQ密码', val: data.password},
                {ph: '输入手机号码', val: data.phone},
            ];
            let filled = 0;
            const inputs = document.querySelectorAll('input');
            for (const inp of inputs) {
                for (const f of fields) {
                    if (inp.placeholder && inp.placeholder.includes(f.ph) && f.val) {
                        inp.focus();
                        inp.value = f.val;
                        inp.dispatchEvent(new Event('input', {bubbles: true}));
                        inp.dispatchEvent(new Event('change', {bubbles: true}));
                        filled++;
                        break;
                    }
                }
            }
            return filled;
        }""", {
            'nickname': account_info.first_name + account_info.last_name,
            'password': account_info.password,
            'phone': account_info.phone or '',
        })
        print(f"    JS 填写了 {filled} 个字段")
        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        try:
            await page.locator('button:has-text("立即注册")').first.click(timeout=10000)
            print("    已点击立即注册")
        except Exception:
            await page.evaluate('()=>{const b=Array.from(document.querySelectorAll("button")).find(b=>b.textContent.includes("注册"));if(b)b.click()}')
            print("    已通过 JS 点击注册")
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
