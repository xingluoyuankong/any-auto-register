"""统一运行器 - 管理所有邮箱提供商的注册任务"""
from __future__ import annotations

import asyncio
import json
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional

from .base_email_provider import (
    AccountInfo, BaseEmailProvider, RegistrationResult, RegistrationStatus
)
from .heartbeat import HeartbeatMonitor


class EmailProviderRunner:
    """邮箱提供商注册统一运行器"""

    def __init__(self, proxy: str = None, headless: bool = True,
                 heartbeat_interval: int = None, max_retries: int = 3):
        self.proxy = proxy
        self.headless = headless
        self.max_retries = max_retries
        self.heartbeat = HeartbeatMonitor(interval=heartbeat_interval)
        self.results: dict[str, RegistrationResult] = {}
        self._providers: dict[str, BaseEmailProvider] = {}
        self._pw = None

    def register_provider(self, provider: BaseEmailProvider):
        """注册一个提供商"""
        self._providers[provider.name] = provider
        self.heartbeat.register(
            provider.name,
            provider.display_name,
        )

    def _create_provider(self, name: str) -> BaseEmailProvider:
        """根据名称创建提供商实例"""
        provider_map = {
            "tutanota": "tutanota",
            "mailcom": "mailcom",
            "gmx": "gmx",
            "aol": "aol",
            "proton": "proton",
            "zoho": "zoho",
            "yandex": "yandex",
            "mailru": "mailru",
            "icloud": "icloud",
            "naver": "naver",
            "kakao": "kakao",
            "163": "netease_163",
            "126": "netease_126",
            "yeah": "netease_yeah",
            "qq": "qq",
            "sina": "sina",
            "sohu": "sohu",
        }

        module_name = provider_map.get(name, name)
        try:
            import importlib
            module = importlib.import_module(f"email_providers.{module_name}")
            # 查找子类
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (isinstance(attr, type) and issubclass(attr, BaseEmailProvider)
                        and attr is not BaseEmailProvider):
                    return attr(proxy=self.proxy, headless=self.headless)
            raise ValueError(f"在模块 {module_name} 中未找到 BaseEmailProvider 子类")
        except Exception as e:
            raise ValueError(f"创建提供商 {name} 失败: {e}")

    async def run_single(self, provider_name: str, account_info: AccountInfo = None) -> RegistrationResult:
        """运行单个提供商的注册"""
        provider = self._providers.get(provider_name)
        if not provider:
            provider = self._create_provider(provider_name)
            self._providers[provider_name] = provider

        self.heartbeat.update_state(provider_name, state="running")

        for attempt in range(1, self.max_retries + 1):
            try:
                print(f"\n{'='*60}")
                print(f"[Runner] {provider.display_name} | 尝试 {attempt}/{self.max_retries}")
                print(f"{'='*60}")

                if self._pw is None:
                    from playwright.async_api import async_playwright
                    self._pw = await async_playwright().__aenter__()

                result = await provider.run_registration(account_info, self._pw)
                self.results[provider_name] = result

                if result.status == RegistrationStatus.COMPLETED:
                    self.heartbeat.mark_completed(provider_name)
                    print(f"\n✅ [{provider.display_name}] 注册完成! 耗时: {result.total_duration:.1f}s")
                elif result.status == RegistrationStatus.PARTIAL:
                    self.heartbeat.update_state(provider_name, state="completed")
                    print(f"\n⚠️ [{provider.display_name}] 部分完成! 耗时: {result.total_duration:.1f}s")
                else:
                    self.heartbeat.mark_failed(provider_name, "; ".join(result.errors))
                    print(f"\n❌ [{provider.display_name}] 注册失败: {'; '.join(result.errors)}")

                # 保存结果
                filepath = result.save()
                print(f"   结果已保存: {filepath}")
                return result

            except Exception as e:
                self.heartbeat.record_error(provider_name, str(e))
                print(f"\n❌ [{provider_name}] 尝试 {attempt} 失败: {e}")
                traceback.print_exc()

                if attempt < self.max_retries:
                    wait_time = attempt * 10
                    print(f"   等待 {wait_time}s 后重试...")
                    await asyncio.sleep(wait_time)

        # 所有重试都失败
        self.heartbeat.mark_failed(provider_name, "所有重试均失败")
        result = RegistrationResult(
            provider=provider_name,
            display_name=provider.display_name,
            status=RegistrationStatus.FAILED,
            started_at=time.time(),
            finished_at=time.time(),
            errors=["所有重试均失败"],
        )
        self.results[provider_name] = result
        result.save()
        return result

    async def run_serial(self, provider_names: list[str]) -> dict[str, RegistrationResult]:
        """串行运行多个提供商"""
        await self.heartbeat.start()

        for name in provider_names:
            try:
                await self.run_single(name)
            except Exception as e:
                print(f"❌ [{name}] 运行异常: {e}")

        await self.heartbeat.stop()
        return self.results

    async def run_parallel(self, provider_names: list[str],
                           concurrency: int = 3) -> dict[str, RegistrationResult]:
        """并行运行多个提供商（限制并发数）"""
        await self.heartbeat.start()
        semaphore = asyncio.Semaphore(concurrency)

        async def _run_with_semaphore(name: str):
            async with semaphore:
                return await self.run_single(name)

        tasks = [_run_with_semaphore(name) for name in provider_names]
        await asyncio.gather(*tasks, return_exceptions=True)

        await self.heartbeat.stop()
        return self.results

    async def cleanup(self):
        """清理资源"""
        if self._pw:
            try:
                await self._pw.__aexit__(None, None, None)
            except Exception:
                pass
            self._pw = None

    def print_summary(self):
        """打印汇总报告"""
        print(f"\n{'='*70}")
        print(f"{'邮箱提供商注册汇总报告':^60}")
        print(f"{'='*70}")
        print(f"运行时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"提供商总数: {len(self.results)}")
        print(f"{'-'*70}")

        completed = []
        partial = []
        failed = []

        for name, result in self.results.items():
            if result.status == RegistrationStatus.COMPLETED:
                completed.append(result)
            elif result.status == RegistrationStatus.PARTIAL:
                partial.append(result)
            else:
                failed.append(result)

        print(f"\n✅ 完成: {len(completed)}")
        for r in completed:
            skipped = sum(1 for s in r.steps
                         if hasattr(s, 'status') and s.status.value == 'skipped')
            total = len(r.steps)
            print(f"   {r.display_name:20s} | {total-skipped}/{total} 步骤完成 | {r.total_duration:.1f}s")

        print(f"\n⚠️ 部分完成: {len(partial)}")
        for r in partial:
            success = sum(1 for s in r.steps
                         if hasattr(s, 'status') and s.status.value == 'success')
            skipped = sum(1 for s in r.steps
                         if hasattr(s, 'status') and s.status.value == 'skipped')
            total = len(r.steps)
            print(f"   {r.display_name:20s} | {success}成功 + {skipped}跳过 / {total}总 | {r.total_duration:.1f}s")

        print(f"\n❌ 失败: {len(failed)}")
        for r in failed:
            err = "; ".join(r.errors[:2]) if r.errors else "未知错误"
            print(f"   {r.display_name:20s} | {err[:60]}")

        print(f"\n{'='*70}")

        # 保存汇总到文件
        summary = {
            "timestamp": datetime.now().isoformat(),
            "total": len(self.results),
            "completed": len(completed),
            "partial": len(partial),
            "failed": len(failed),
            "providers": {name: result.to_dict() for name, result in self.results.items()},
        }
        summary_file = str(Path(__file__).parent / "results" / "summary.json")
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"汇总报告已保存: {summary_file}")
