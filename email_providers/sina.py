"""新浪邮箱自动注册

注意: Sina 注册页面可能有反机器人检测，输入框需要较长时间加载。
使用 domcontentloaded + 长等待策略。
"""
from __future__ import annotations
import asyncio
from .base_email_provider import BaseEmailProvider, AccountInfo


class SinaProvider(BaseEmailProvider):
    name = "sina"
    display_name = "新浪邮箱"
    register_url = "https://mail.sina.com.cn/register/regmail.php"

    has_captcha = True
    captcha_type = "slider"
    requires_phone = True
    phone_optional = False

    steps = [
        {"id": 1, "name": "navigate", "description": "打开新浪邮箱注册页面", "skippable": False},
        {"id": 2, "name": "fill_info", "description": "填写用户名、密码", "skippable": False},
        {"id": 3, "name": "captcha", "description": "滑块验证码", "skippable": True, "skip_reason": "跳过滑块验证码"},
        {"id": 4, "name": "phone_verify", "description": "手机验证", "skippable": True, "skip_reason": "需要手机号验证（跳过）"},
        {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
        {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
    ]

    async def navigate_to_register(self, page) -> None:
        await page.goto(self.register_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(8)  # 增加等待时间

    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        # 等待输入框出现
        try:
            await page.wait_for_selector('input[type="text"], input[type="password"], input[name="username"]', timeout=20000)
        except Exception:
            # 尝试 iframe
            frames = page.frames
            for frame in frames:
                if frame != page.main_frame:
                    try:
                        await frame.wait_for_selector('input[type="text"]', timeout=5000)
                        print(f"    在 iframe 中找到输入框")
                    except Exception:
                        pass

        # JS 填写
        filled = await page.evaluate("""(data) => {
            let filled = 0;
            const inputs = document.querySelectorAll('input');
            for (const inp of inputs) {
                if (inp.type === 'text' && !inp.value) {
                    inp.focus(); inp.value = data.username;
                    inp.dispatchEvent(new Event('input', {bubbles: true}));
                    filled++; break;
                }
            }
            for (const inp of inputs) {
                if (inp.type === 'password' && !inp.value) {
                    inp.focus(); inp.value = data.password;
                    inp.dispatchEvent(new Event('input', {bubbles: true}));
                    filled++; break;
                }
            }
            return filled;
        }""", {'username': account_info.username, 'password': account_info.password})
        print(f"    JS 填写了 {filled} 个字段")
        await asyncio.sleep(1)

    async def submit_registration(self, page) -> None:
        await page.evaluate('()=>{const b=document.querySelector("button,a.register-btn,input[type=submit]");if(b)b.click();else{const a=Array.from(document.querySelectorAll("a,button")).find(e=>e.textContent.includes("注册"));if(a)a.click()}}')
        print("    已点击注册")
        await asyncio.sleep(5)

    async def verify_registration_success(self, page) -> bool:
        return await self._default_verify(page)
