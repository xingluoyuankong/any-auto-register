"""Enhanced Concurrent Runtime - 增强并发运行时

提供真正的高并发执行能力，解决串行瓶颈问题
"""
from __future__ import annotations

import asyncio
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set
from queue import Queue, Empty
import logging

from application.tasks import claim_next_runnable_task, execute_task, mark_incomplete_tasks_interrupted

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class TaskWorkerState:
    """任务工作状态"""
    task_id: str
    platform: str = ""
    account_keys: Set[str] = field(default_factory=set)
    start_time: float = field(default_factory=time.time)
    future: Optional[ThreadPoolExecutor] = None


class EnhancedConcurrentRuntime:
    """增强并发运行时 - 解决串行瓶颈"""
    
    def __init__(
        self, 
        *, 
        max_parallel_tasks: int = 10,  # 增加并发数
        max_parallel_per_platform: int = 3,  # 增加平台并发
        poll_interval: float = 0.1,  # 减少轮询间隔
        use_async: bool = True  # 启用异步模式
    ):
        self.max_parallel_tasks = max_parallel_tasks
        self.max_parallel_per_platform = max_parallel_per_platform
        self.poll_interval = poll_interval
        self.use_async = use_async
        
        self._running = False
        self._dispatcher: Optional[threading.Thread] = None
        self._workers: Dict[str, TaskWorkerState] = {}
        self._lock = threading.RLock()  # 使用可重入锁
        self._task_queue = Queue()
        self._executor = ThreadPoolExecutor(max_workers=max_parallel_tasks, thread_name_prefix="enhanced-task")
        
        # 统计信息
        self._stats = {
            'total_tasks': 0,
            'completed_tasks': 0,
            'failed_tasks': 0,
            'active_workers': 0,
            'platform_distribution': {}
        }
        
        logger.info(f"[EnhancedRuntime] 初始化完成，最大并发: {max_parallel_tasks}, 平台并发: {max_parallel_per_platform}")
    
    def start(self) -> None:
        """启动增强并发运行时"""
        with self._lock:
            if self._running:
                return
            self._running = True
            mark_incomplete_tasks_interrupted()
            
            # 启动调度器
            self._dispatcher = threading.Thread(target=self._dispatch_loop, daemon=True, name="enhanced-dispatcher")
            self._dispatcher.start()
            
            # 启动任务处理器
            for i in range(self.max_parallel_tasks):
                worker = threading.Thread(target=self._worker_loop, daemon=True, name=f"enhanced-worker-{i}")
                worker.start()
            
            logger.info("[EnhancedRuntime] 已启动")
    
    def stop(self) -> None:
        """停止运行时"""
        with self._lock:
            self._running = False
        self._executor.shutdown(wait=True)
        logger.info("[EnhancedRuntime] 已停止")
    
    def wake_up(self) -> None:
        """唤醒调度器"""
        self._task_queue.put(None)  # 唤醒信号
    
    def _dispatch_loop(self) -> None:
        """调度循环 - 负责发现和分发任务"""
        while self._running:
            try:
                self._reap_workers()
                self._dispatch_tasks()
                time.sleep(self.poll_interval)
            except Exception as e:
                logger.error(f"[EnhancedRuntime] 调度循环错误: {e}")
                time.sleep(1.0)
    
    def _dispatch_tasks(self) -> None:
        """分发任务到队列"""
        with self._lock:
            # 计算当前运行状态
            running_platform_counts: Dict[str, int] = {}
            busy_account_keys: Set[str] = set()
            
            for state in self._workers.values():
                if state.platform:
                    running_platform_counts[state.platform] = running_platform_counts.get(state.platform, 0) + 1
                busy_account_keys.update(state.account_keys)
            
            # 获取可运行的任务
            available_slots = self.max_parallel_tasks - len(self._workers)
            
            while available_slots > 0 and self._running:
                task_info = claim_next_runnable_task(
                    running_platform_counts=running_platform_counts,
                    busy_account_keys=busy_account_keys,
                    max_parallel_per_platform=self.max_parallel_per_platform,
                )
                
                if not task_info:
                    break
                
                task_id = task_info["id"]
                
                # 添加到任务队列
                self._task_queue.put(task_info)
                
                # 更新统计
                self._stats['total_tasks'] += 1
                platform = str(task_info.get("platform", "") or "")
                self._stats['platform_distribution'][platform] = self._stats['platform_distribution'].get(platform, 0) + 1
                
                # 更新运行状态
                self._workers[task_id] = TaskWorkerState(
                    task_id=task_id,
                    platform=platform,
                    account_keys=set(task_info.get("account_keys") or []),
                )
                
                if platform:
                    running_platform_counts[platform] = running_platform_counts.get(platform, 0) + 1
                busy_account_keys.update(set(task_info.get("account_keys") or []))
                
                available_slots -= 1
                logger.debug(f"[EnhancedRuntime] 分发任务: {task_id} ({platform})")
    
    def _worker_loop(self) -> None:
        """工作线程循环 - 负责执行任务"""
        while self._running:
            try:
                # 从队列获取任务
                task_info = self._task_queue.get(timeout=1.0)
                if task_info is None:  # 唤醒信号
                    continue
                
                task_id = task_info["id"]
                logger.debug(f"[EnhancedRuntime] 开始执行任务: {task_id}")
                
                # 执行任务
                try:
                    execute_task(task_id)
                    with self._lock:
                        self._stats['completed_tasks'] += 1
                    logger.debug(f"[EnhancedRuntime] 任务完成: {task_id}")
                except Exception as e:
                    with self._lock:
                        self._stats['failed_tasks'] += 1
                    logger.error(f"[EnhancedRuntime] 任务失败: {task_id}, 错误: {e}")
                finally:
                    with self._lock:
                        self._workers.pop(task_id, None)
                        self._stats['active_workers'] = max(0, self._stats['active_workers'] - 1)
                
            except Empty:
                continue
            except Exception as e:
                logger.error(f"[EnhancedRuntime] 工作线程错误: {e}")
    
    def _reap_workers(self) -> None:
        """清理已完成的任务"""
        with self._lock:
            completed = []
            for task_id, state in self._workers.items():
                # 检查任务是否超时
                if time.time() - state.start_time > 300:  # 5分钟超时
                    logger.warning(f"[EnhancedRuntime] 任务超时: {task_id}")
                    completed.append(task_id)
            
            for task_id in completed:
                self._workers.pop(task_id, None)
    
    def get_stats(self) -> Dict:
        """获取运行统计"""
        with self._lock:
            return {
                **self._stats,
                'active_workers': len(self._workers),
                'max_parallel_tasks': self.max_parallel_tasks,
                'max_parallel_per_platform': self.max_parallel_per_platform,
                'running': self._running,
            }
    
    def submit_task(self, task_info: Dict) -> None:
        """直接提交任务"""
        self._task_queue.put(task_info)


# 全局增强运行时实例
enhanced_runtime = EnhancedConcurrentRuntime(
    max_parallel_tasks=50,
    max_parallel_per_platform=10,
    poll_interval=0.05,
    use_async=True
)
