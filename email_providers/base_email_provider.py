"""邮箱提供商注册基类"""
from __future__ import annotations

import asyncio
import json
import random
import string
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional

RESULTS_DIR = Path(__file__).parent / "results"
RESULTS_DIR.mkdir(exist_ok=True)


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    SKIPPED = "skipped"      # 人机验证等需跳过的步骤
    FAILED = "failed"
    TIMEOUT = "timeout"


class RegistrationStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    PARTIAL = "partial"      # 部分步骤完成


@dataclass
class StepResult:
    step_id: int
    step_name: str
    status: StepStatus
    started_at: float = 0.0
    finished_at: float = 0.0
    duration: float = 0.0
    detail: str = ""
    screenshot: str = ""     # 截图文件路径
    error: str = ""
    skipped_reason: str = ""  # 跳过原因

    def to_dict(self):
        d = asdict(self)
        d["status"] = self.status.value
        return d


@dataclass
class RegistrationResult:
    provider: str
    display_name: str
    status: RegistrationStatus
    started_at: float = 0.0
    finished_at: float = 0.0
    total_duration: float = 0.0
    email: str = ""
    password: str = ""
    steps: list = field(default_factory=list)
    errors: list = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def to_dict(self):
        d = asdict(self)
        d["status"] = self.status.value
        d["steps"] = [s.to_dict() if isinstance(s, StepResult) else s for s in self.steps]
        return d

    def save(self, filepath: str = None):
        if filepath is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filepath = str(RESULTS_DIR / f"{self.provider}_{ts}.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=2)
        return filepath


@dataclass
class AccountInfo:
    first_name: str = ""
    last_name: str = ""
    username: str = ""
    email: str = ""
    password: str = ""
    birthday_year: int = 0
    birthday_month: int = 0
    birthday_day: int = 0
    gender: str = ""
    country: str = ""
    phone: str = ""
    recovery_email: str = ""
    extra: dict = field(default_factory=dict)

    @staticmethod
    def generate(provider_name: str = "") -> "AccountInfo":
        """生成随机账号信息"""
        first_names = ["James", "John", "Robert", "Michael", "David", "William", "Richard", "Joseph", "Thomas", "Charles"]
        last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]

        first = random.choice(first_names)
        last = random.choice(last_names)
        rand_num = random.randint(10000, 99999)
        username = f"{first.lower()}{last.lower()}{rand_num}"
        password = "".join(random.choices(string.ascii_letters + string.digits + "!@#$%", k=16))
        year = random.randint(1985, 2000)
        month = random.randint(1, 12)
        day = random.randint(1, 28)

        return AccountInfo(
            first_name=first,
            last_name=last,
            username=username,
            email=f"{username}@{provider_name}.com" if provider_name else "",
            password=password,
            birthday_year=year,
            birthday_month=month,
            birthday_day=day,
            gender=random.choice(["male", "female"]),
            country="US",
        )


class BaseEmailProvider(ABC):
    """邮箱提供商注册基类"""

    # 子类必须定义
    name: str = ""
    display_name: str = ""
    register_url: str = ""

    # 验证信息
    has_captcha: bool = False
    captcha_type: str = "none"  # none / hcaptcha / recaptcha / slider
    requires_phone: bool = False
    phone_optional: bool = False  # 手机号是否可选

    # 注册步骤定义（子类覆盖）
    steps: list[dict] = []

    def __init__(self, proxy: str = None, headless: bool = True):
        self.proxy = proxy
        self.headless = headless
        self._page = None
        self._context = None
        self._browser = None
        self._step_results: list[StepResult] = []
        self._current_step = 0
        self._error_count = 0
        self._last_activity = time.time()

    def get_steps(self) -> list[dict]:
        """返回注册步骤列表"""
        if self.steps:
            return self.steps
        return [
            {"id": 1, "name": "navigate", "description": "打开注册页面", "skippable": False},
            {"id": 2, "name": "fill_info", "description": "填写基本信息", "skippable": False},
            {"id": 3, "name": "captcha", "description": "人机验证", "skippable": True, "skip_reason": "人机验证步骤"},
            {"id": 4, "name": "phone_verify", "description": "手机验证", "skippable": True, "skip_reason": "手机验证步骤"},
            {"id": 5, "name": "submit", "description": "提交注册", "skippable": False},
            {"id": 6, "name": "verify", "description": "验证注册成功", "skippable": False},
        ]

    def _record_step(self, step_id: int, step_name: str, status: StepStatus,
                     detail: str = "", error: str = "", skipped_reason: str = ""):
        now = time.time()
        # 找到并更新已有步骤，或新增
        for sr in self._step_results:
            if sr.step_id == step_id:
                sr.status = status
                sr.finished_at = now
                sr.duration = now - sr.started_at if sr.started_at else 0
                sr.detail = detail
                sr.error = error
                sr.skipped_reason = skipped_reason
                self._last_activity = now
                return sr

        sr = StepResult(
            step_id=step_id,
            step_name=step_name,
            status=status,
            started_at=now,
            finished_at=now,
            detail=detail,
            error=error,
            skipped_reason=skipped_reason,
        )
        self._step_results.append(sr)
        self._last_activity = now
        return sr

    def _start_step(self, step_id: int, step_name: str):
        now = time.time()
        sr = StepResult(
            step_id=step_id,
            step_name=step_name,
            status=StepStatus.RUNNING,
            started_at=now,
        )
        # 替换或追加
        self._step_results = [s for s in self._step_results if s.step_id != step_id]
        self._step_results.append(sr)
        self._current_step = step_id
        self._last_activity = now
        return sr

    async def _take_screenshot(self, page, label: str = "") -> str:
        """截图并返回文件路径"""
        try:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{self.name}_{label}_{ts}.png"
            filepath = str(RESULTS_DIR / filename)
            await page.screenshot(path=filepath, full_page=True)
            return filepath
        except Exception:
            return ""

    async def _init_browser(self, playwright):
        """初始化浏览器"""
        browser_type = playwright.chromium
        launch_args = {
            "headless": self.headless,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
                "--no-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
            ],
        }
        if self.proxy:
            launch_args["proxy"] = {"server": self.proxy}

        self._browser = await browser_type.launch(**launch_args)
        self._context = await self._browser.new_context(
            viewport={"width": 1280, "height": 800},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            locale="en-US",
        )
        self._page = await self._context.new_page()
        return self._page

    async def _close_browser(self):
        """关闭浏览器"""
        try:
            if self._context:
                await self._context.close()
            if self._browser:
                await self._browser.close()
        except Exception:
            pass
        finally:
            self._page = None
            self._context = None
            self._browser = None

    # ── 子类需实现的方法 ──

    @abstractmethod
    async def navigate_to_register(self, page) -> None:
        """导航到注册页面"""
        ...

    @abstractmethod
    async def fill_basic_info(self, page, account_info: AccountInfo) -> None:
        """填写基本信息"""
        ...

    async def handle_captcha(self, page) -> bool:
        """处理验证码（默认跳过）"""
        return False

    async def handle_phone_verification(self, page) -> bool:
        """处理手机验证（默认跳过）"""
        return False

    @abstractmethod
    async def submit_registration(self, page) -> None:
        """提交注册"""
        ...

    @abstractmethod
    async def verify_registration_success(self, page) -> bool:
        """验证注册是否成功（子类可覆盖）"""
        return await self._default_verify(page)

    async def _default_verify(self, page) -> bool:
        """默认验证逻辑：检查页面是否已离开注册表单"""
        try:
            await asyncio.sleep(5)
            url = page.url
            text = await page.evaluate("() => document.body.innerText")
            text_lower = text.lower()
            text_preview = text[:300].replace('\n', ' ').strip()

            print(f"    [verify] URL: {url}")
            print(f"    [verify] Text preview: {text_preview[:150]}")

            # 成功指标
            success_keywords = [
                "success", "welcome", "account created", "inbox", "congratulations",
                "your email", "verify", "verification", "check your",
                "注册成功", "验证", "成功", "欢迎",
            ]
            for kw in success_keywords:
                if kw in text_lower:
                    print(f"    [verify] 命中成功关键词: {kw}")
                    return True

            # 如果 URL 已变化（不再是注册页），也视为流程已推进
            if self.register_url:
                from urllib.parse import urlparse
                reg_domain = urlparse(self.register_url).netloc
                cur_domain = urlparse(url).netloc
                if reg_domain != cur_domain:
                    print(f"    [verify] 域名已变化: {reg_domain} -> {cur_domain}")
                    return True

            # 检查页面上是否有明确的错误信息
            error_keywords = ["error", "failed", "invalid", "already exists", "already taken",
                             "错误", "失败", "已被使用", "try again"]
            for kw in error_keywords:
                if kw in text_lower:
                    print(f"    [verify] 命中错误关键词: {kw}")
                    return False

            # 如果页面内容与注册表单不同（没有输入框了），视为流程已推进
            visible_inputs = await page.locator('input[type="text"]:visible, input[type="email"]:visible, input[type="password"]:visible').count()
            if visible_inputs == 0:
                print(f"    [verify] 页面无输入框，流程已推进")
                return True

            print(f"    [verify] 页面仍有 {visible_inputs} 个输入框，可能未成功")
            return False
        except Exception as e:
            print(f"    [verify] 异常: {e}")
            return False

    async def run_registration(self, account_info: AccountInfo = None,
                                playwright_instance=None) -> RegistrationResult:
        """执行完整注册流程"""
        if account_info is None:
            account_info = AccountInfo.generate(self.name)
        self._account_info = account_info  # 保存引用供 submit_registration 等使用

        result = RegistrationResult(
            provider=self.name,
            display_name=self.display_name,
            status=RegistrationStatus.RUNNING,
            started_at=time.time(),
        )

        pw = playwright_instance
        should_close_pw = False

        try:
            if pw is None:
                from playwright.async_api import async_playwright
                pw = await async_playwright().__aenter__()
                should_close_pw = True

            page = await self._init_browser(pw)
            steps = self.get_steps()

            for step_def in steps:
                step_id = step_def["id"]
                step_name = step_def["name"]
                step_desc = step_def.get("description", step_name)
                skippable = step_def.get("skippable", False)
                skip_reason = step_def.get("skip_reason", "")

                # 检查是否是人机验证或手机验证步骤
                if skippable:
                    if step_name == "captcha" and self.has_captcha:
                        self._start_step(step_id, step_desc)
                        self._record_step(step_id, step_desc, StepStatus.SKIPPED,
                                         skipped_reason=skip_reason or f"跳过{step_desc}步骤")
                        print(f"  [{self.display_name}] 步骤 {step_id}: {step_desc} → 跳过 ({skip_reason})")
                        continue
                    elif step_name == "phone_verify" and (self.requires_phone or self.phone_optional):
                        self._start_step(step_id, step_desc)
                        reason = skip_reason or "跳过手机验证步骤"
                        if self.requires_phone:
                            reason = "需要手机号验证（跳过）"
                        else:
                            reason = "手机号可选（跳过）"
                        self._record_step(step_id, step_desc, StepStatus.SKIPPED,
                                         skipped_reason=reason)
                        print(f"  [{self.display_name}] 步骤 {step_id}: {step_desc} → 跳过 ({reason})")
                        continue

                # 执行实际步骤
                self._start_step(step_id, step_desc)
                try:
                    if step_name == "navigate":
                        await self.navigate_to_register(page)
                    elif step_name == "fill_info":
                        await self.fill_basic_info(page, account_info)
                    elif step_name == "captcha":
                        await self.handle_captcha(page)
                    elif step_name == "phone_verify":
                        await self.handle_phone_verification(page)
                    elif step_name == "submit":
                        await self.submit_registration(page)
                    elif step_name == "verify":
                        success = await self.verify_registration_success(page)
                        if not success:
                            self._record_step(step_id, step_desc, StepStatus.FAILED,
                                             error="注册结果验证失败")
                            result.status = RegistrationStatus.FAILED
                            result.errors.append(f"步骤 {step_id} 验证失败")
                            break

                    self._record_step(step_id, step_desc, StepStatus.SUCCESS)
                    print(f"  [{self.display_name}] 步骤 {step_id}: {step_desc} → 成功")

                except Exception as e:
                    self._error_count += 1
                    screenshot = await self._take_screenshot(page, f"error_step{step_id}")
                    self._record_step(step_id, step_desc, StepStatus.FAILED,
                                     error=str(e))
                    result.errors.append(f"步骤 {step_id} ({step_desc}): {e}")
                    print(f"  [{self.display_name}] 步骤 {step_id}: {step_desc} → 失败: {e}")

                    if not skippable:
                        result.status = RegistrationStatus.FAILED
                        break

            # 最终状态
            if result.status == RegistrationStatus.RUNNING:
                all_success = all(
                    s.status in (StepStatus.SUCCESS, StepStatus.SKIPPED)
                    for s in self._step_results
                )
                result.status = RegistrationStatus.COMPLETED if all_success else RegistrationStatus.PARTIAL

        except Exception as e:
            result.status = RegistrationStatus.FAILED
            result.errors.append(f"注册流程异常: {e}")
            print(f"  [{self.display_name}] 注册流程异常: {e}")

        finally:
            result.finished_at = time.time()
            result.total_duration = result.finished_at - result.started_at
            result.steps = list(self._step_results)
            result.email = account_info.email or account_info.username
            result.password = account_info.password

            try:
                await self._close_browser()
            except Exception:
                pass

            if should_close_pw:
                try:
                    await pw.__aexit__(None, None, None)
                except Exception:
                    pass

        return result
