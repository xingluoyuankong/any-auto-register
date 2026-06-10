"""心跳检查系统 - 确保注册任务持续运行"""
from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Callable, Optional


class TaskState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    STUCK = "stuck"
    FAILED = "failed"
    COMPLETED = "completed"
    COOLDOWN = "cooldown"


@dataclass
class ProviderHeartbeat:
    provider_name: str
    display_name: str
    state: TaskState = TaskState.IDLE
    current_step: int = 0
    total_steps: int = 0
    last_activity: float = 0.0
    last_heartbeat: float = 0.0
    error_count: int = 0
    consecutive_failures: int = 0
    restart_count: int = 0
    started_at: float = 0.0
    task: Optional[asyncio.Task] = None
    page_alive: bool = True
    cooldown_until: float = 0.0
    last_error: str = ""

    def to_dict(self):
        return {
            "provider": self.provider_name,
            "display_name": self.display_name,
            "state": self.state.value,
            "current_step": self.current_step,
            "total_steps": self.total_steps,
            "last_activity_ago": f"{time.time() - self.last_activity:.0f}s" if self.last_activity else "never",
            "error_count": self.error_count,
            "consecutive_failures": self.consecutive_failures,
            "restart_count": self.restart_count,
            "uptime": f"{time.time() - self.started_at:.0f}s" if self.started_at else "0s",
            "page_alive": self.page_alive,
            "last_error": self.last_error[:200] if self.last_error else "",
        }


class HeartbeatMonitor:
    """心跳监控器"""

    STUCK_THRESHOLD = 15 * 60      # 15分钟无活动 = 卡死
    MAX_CONSECUTIVE_FAILURES = 5   # 连续失败5次触发冷却
    COOLDOWN_DURATION = 5 * 60     # 冷却5分钟
    DEFAULT_INTERVAL = 12 * 60     # 默认12分钟检查一次
    PAGE_TIMEOUT = 30 * 1000       # 页面响应超时30秒

    def __init__(self, interval: int = None):
        self.interval = interval or self.DEFAULT_INTERVAL
        self.providers: dict[str, ProviderHeartbeat] = {}
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._log_file = str(Path(__file__).parent / "results" / "heartbeat.log")
        self._restart_callbacks: dict[str, Callable] = {}

    def register(self, provider_name: str, display_name: str,
                 restart_callback: Callable = None):
        """注册一个提供商到心跳监控"""
        self.providers[provider_name] = ProviderHeartbeat(
            provider_name=provider_name,
            display_name=display_name,
            started_at=time.time(),
            last_activity=time.time(),
        )
        if restart_callback:
            self._restart_callbacks[provider_name] = restart_callback

    def update_state(self, provider_name: str, **kwargs):
        """更新提供商状态"""
        hb = self.providers.get(provider_name)
        if not hb:
            return
        for k, v in kwargs.items():
            if hasattr(hb, k):
                setattr(hb, k, v)
        hb.last_activity = time.time()
        hb.last_heartbeat = time.time()

    def update_step(self, provider_name: str, current: int, total: int):
        """更新当前步骤"""
        hb = self.providers.get(provider_name)
        if hb:
            hb.current_step = current
            hb.total_steps = total
            hb.last_activity = time.time()

    def record_error(self, provider_name: str, error: str):
        """记录错误"""
        hb = self.providers.get(provider_name)
        if hb:
            hb.error_count += 1
            hb.consecutive_failures += 1
            hb.last_error = error
            hb.last_activity = time.time()

    def record_success(self, provider_name: str):
        """记录成功（重置连续失败计数）"""
        hb = self.providers.get(provider_name)
        if hb:
            hb.consecutive_failures = 0
            hb.last_activity = time.time()

    def mark_completed(self, provider_name: str):
        """标记完成"""
        hb = self.providers.get(provider_name)
        if hb:
            hb.state = TaskState.COMPLETED
            hb.last_activity = time.time()

    def mark_failed(self, provider_name: str, error: str = ""):
        """标记失败"""
        hb = self.providers.get(provider_name)
        if hb:
            hb.state = TaskState.FAILED
            hb.last_error = error
            hb.last_activity = time.time()

    async def _check_page_alive(self, page) -> bool:
        """检查页面是否还活着"""
        try:
            result = await asyncio.wait_for(
                page.evaluate("() => document.readyState"),
                timeout=self.PAGE_TIMEOUT / 1000
            )
            return result in ("complete", "interactive")
        except Exception:
            return False

    async def _check_stuck_providers(self):
        """检查是否有卡死的提供商"""
        now = time.time()
        for name, hb in self.providers.items():
            if hb.state not in (TaskState.RUNNING, TaskState.STUCK):
                continue

            time_since_activity = now - hb.last_activity

            # 检查是否卡死
            if time_since_activity > self.STUCK_THRESHOLD:
                hb.state = TaskState.STUCK
                self._log(f"Provider: {name} | STUCK | 无活动 {time_since_activity:.0f}s | 尝试重启")
                await self._try_restart(name)

            # 检查连续失败
            elif hb.consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
                hb.state = TaskState.COOLDOWN
                hb.cooldown_until = now + self.COOLDOWN_DURATION
                self._log(f"Provider: {name} | COOLDOWN | 连续失败 {hb.consecutive_failures} 次 | 冷却 {self.COOLDOWN_DURATION}s")

            # 检查任务是否已结束
            elif hb.task and hb.task.done():
                exc = hb.task.exception() if not hb.task.cancelled() else None
                if exc:
                    hb.state = TaskState.FAILED
                    hb.last_error = str(exc)
                    self._log(f"Provider: {name} | TASK_DONE_WITH_ERROR | {exc}")
                else:
                    hb.state = TaskState.COMPLETED
                    self._log(f"Provider: {name} | TASK_COMPLETED")

    async def _check_cooldown_providers(self):
        """检查冷却中的提供商"""
        now = time.time()
        for name, hb in self.providers.items():
            if hb.state == TaskState.COOLDOWN and now >= hb.cooldown_until:
                hb.state = TaskState.IDLE
                hb.consecutive_failures = 0
                self._log(f"Provider: {name} | COOLDOWN_ENDED | 恢复就绪")
                await self._try_restart(name)

    async def _try_restart(self, provider_name: str):
        """尝试重启提供商任务"""
        hb = self.providers.get(provider_name)
        if not hb:
            return

        callback = self._restart_callbacks.get(provider_name)
        if callback:
            hb.restart_count += 1
            hb.state = TaskState.RUNNING
            hb.last_activity = time.time()
            self._log(f"Provider: {provider_name} | RESTARTING | 重启次数: {hb.restart_count}")
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback()
                else:
                    callback()
            except Exception as e:
                self._log(f"Provider: {provider_name} | RESTART_FAILED | {e}")
                hb.state = TaskState.FAILED
                hb.last_error = str(e)
        else:
            self._log(f"Provider: {provider_name} | NO_RESTART_CALLBACK | 无法自动重启")

    def _log(self, message: str):
        """写入心跳日志"""
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        line = f"[{ts}] [HEARTBEAT] {message}"
        print(line)
        try:
            Path(self._log_file).parent.mkdir(parents=True, exist_ok=True)
            with open(self._log_file, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass

    async def _heartbeat_loop(self):
        """心跳主循环"""
        self._log("=" * 60)
        self._log("心跳监控启动")
        self._log(f"检查间隔: {self.interval}s ({self.interval // 60}min)")
        self._log(f"监控提供商: {len(self.providers)}")
        self._log("=" * 60)

        while self._running:
            try:
                await self._check_stuck_providers()
                await self._check_cooldown_providers()
                self._print_status()
                self._save_status()
            except Exception as e:
                self._log(f"心跳检查异常: {e}")

            await asyncio.sleep(self.interval)

    def _print_status(self):
        """打印所有提供商状态"""
        self._log("-" * 50)
        for name, hb in self.providers.items():
            state_icon = {
                TaskState.IDLE: "⬜",
                TaskState.RUNNING: "🟢",
                TaskState.STUCK: "🔴",
                TaskState.FAILED: "❌",
                TaskState.COMPLETED: "✅",
                TaskState.COOLDOWN: "⏳",
            }.get(hb.state, "❓")

            step_info = f"Step {hb.current_step}/{hb.total_steps}" if hb.total_steps else "N/A"
            activity = f"{time.time() - hb.last_activity:.0f}s ago" if hb.last_activity else "never"

            self._log(
                f"Provider: {hb.display_name:15s} | {state_icon} {hb.state.value:10s} | "
                f"{step_info:12s} | Last: {activity:10s} | "
                f"Errors: {hb.error_count} | Restarts: {hb.restart_count}"
            )
        self._log("-" * 50)

    def _save_status(self):
        """保存状态到 JSON 文件"""
        try:
            status_file = str(Path(__file__).parent / "results" / "heartbeat_status.json")
            status = {
                "timestamp": datetime.now().isoformat(),
                "interval_seconds": self.interval,
                "providers": {name: hb.to_dict() for name, hb in self.providers.items()},
                "summary": {
                    "total": len(self.providers),
                    "running": sum(1 for hb in self.providers.values() if hb.state == TaskState.RUNNING),
                    "completed": sum(1 for hb in self.providers.values() if hb.state == TaskState.COMPLETED),
                    "failed": sum(1 for hb in self.providers.values() if hb.state == TaskState.FAILED),
                    "stuck": sum(1 for hb in self.providers.values() if hb.state == TaskState.STUCK),
                    "cooldown": sum(1 for hb in self.providers.values() if hb.state == TaskState.COOLDOWN),
                },
            }
            with open(status_file, "w", encoding="utf-8") as f:
                json.dump(status, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    async def start(self):
        """启动心跳监控"""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._heartbeat_loop())
        self._log("心跳监控任务已启动")

    async def stop(self):
        """停止心跳监控"""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self._log("心跳监控已停止")
        self._save_status()

    def get_summary(self) -> dict:
        """获取摘要"""
        return {
            "total": len(self.providers),
            "states": {name: hb.state.value for name, hb in self.providers.items()},
            "completed": [name for name, hb in self.providers.items() if hb.state == TaskState.COMPLETED],
            "failed": [name for name, hb in self.providers.items() if hb.state == TaskState.FAILED],
            "running": [name for name, hb in self.providers.items() if hb.state == TaskState.RUNNING],
        }
