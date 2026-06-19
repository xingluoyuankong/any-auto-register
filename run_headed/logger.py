"""
增强日志系统 - 带卡死检测、截图保存、详细错误分析
"""
import os
import sys
import time
import threading
import traceback
from datetime import datetime
from pathlib import Path

class EnhancedLogger:
    """增强日志系统，支持超时卡死检测、错误截图、HTML抓取"""
    
    def __init__(self, platform_name: str, output_dir: str = None):
        self.platform_name = platform_name
        self.output_dir = Path(output_dir) if output_dir else Path(__file__).parent / "logs"
        self.screenshot_dir = Path(__file__).parent / "screenshots"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        
        # 日志文件
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = self.output_dir / f"{platform_name}_{timestamp}.log"
        
        # 卡死检测
        self._last_log_time = time.time()
        self._deadlock_timeout = 45  # 45秒无日志视为卡死
        self._start_time = time.time()
        self._step_count = 0
        self._error_count = 0
        self._pages = []  # 页面访问记录
        self._monitor_running = False
        self._monitor_thread = None
        self._deadlock_triggered = False
        
        self._write_header()
        self._start_monitor()
    
    def _write_header(self):
        hdr = f"{'='*80}\n"
        hdr += f"[SYSTEM] 平台: {self.platform_name}\n"
        hdr += f"[SYSTEM] 启动时间: {datetime.now().isoformat()}\n"
        hdr += f"[SYSTEM] Python: {sys.version}\n"
        hdr += f"[SYSTEM] 日志文件: {self.log_file}\n"
        hdr += f"{'='*80}\n"
        self._write_raw(hdr)
    
    def _write_raw(self, text: str):
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(text)
    
    def _format_msg(self, level: str, msg: str) -> str:
        elapsed = time.time() - self._start_time
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        return f"[{ts}] [{level}] +{elapsed:6.1f}s | {msg}\n"
    
    def _log(self, level: str, msg: str):
        formatted = self._format_msg(level, msg)
        self._write_raw(formatted)
        self._last_log_time = time.time()
        
        # 控制台输出
        colors = {"STEP": "\033[1;36m", "ERROR": "\033[1;31m", "WARN": "\033[1;33m",
                   "SUCCESS": "\033[1;32m", "CAPTURE": "\033[1;35m", "DEADLOCK": "\033[1;41m"}
        reset = "\033[0m"
        color = colors.get(level, "")
        sys.stdout.write(f"{color}{formatted}{reset}")
        sys.stdout.flush()
    
    def step(self, msg: str):
        """关键步骤日志"""
        self._step_count += 1
        self._log("STEP", f"[第{self._step_count}步] {msg}")
    
    def info(self, msg: str):
        self._log("INFO", msg)
    
    def warn(self, msg: str):
        self._log("WARN", msg)
    
    def error(self, msg: str, exc: Exception = None):
        """错误日志 - 含详细堆栈和异常信息"""
        self._error_count += 1
        error_msg = msg
        if exc:
            tb = traceback.format_exception(type(exc), exc, exc.__traceback__)
            error_msg += f"\n  异常类型: {type(exc).__name__}"
            error_msg += f"\n  异常消息: {str(exc)[:500]}"
            error_msg += f"\n  堆栈跟踪:\n" + "\n".join(f"    {line.rstrip()}" for line in tb[-6:])
        self._log("ERROR", error_msg)
    
    def success(self, msg: str):
        self._log("SUCCESS", msg)
    
    def capture(self, page, label: str = ""):
        """截图并保存HTML - 用于错误分析"""
        ts = datetime.now().strftime("%H%M%S")
        filename_base = f"{self.platform_name}_{ts}_{label or 'capture'}"
        
        screenshot_path = self.screenshot_dir / f"{filename_base}.png"
        html_path = self.screenshot_dir / f"{filename_base}.html"
        
        try:
            if page:
                page.screenshot(path=str(screenshot_path), full_page=False)
                self._log("CAPTURE", f"截图已保存: {screenshot_path}")
        except Exception as e:
            self._log("CAPTURE", f"截图失败: {e}")
        
        try:
            if page:
                content = page.content()
                with open(html_path, "w", encoding="utf-8") as f:
                    f.write(content)
                self._log("CAPTURE", f"HTML已保存: {html_path} ({len(content)} 字符)")
        except Exception as e:
            self._log("CAPTURE", f"HTML保存失败: {e}")
        
        # URL记录
        try:
            if page:
                self._log("CAPTURE", f"当前URL: {page.url}")
        except Exception:
            pass
    
    def page_nav(self, page, label: str = ""):
        """记录页面导航"""
        try:
            url = page.url
            title = ""
            try: 
                title = page.title()
            except Exception:
                pass
            self._pages.append({"url": url, "title": title, "label": label})
            self._log("NAV", f"{label} → {title[:50] if title else 'N/A'} | {url[:120]}")
        except Exception as e:
            self._log("NAV", f"{label} → 页面信息获取失败: {e}")
    
    def is_deadlocked(self) -> bool:
        """检查是否卡死"""
        return (time.time() - self._last_log_time) > self._deadlock_timeout
    
    def _start_monitor(self):
        """启动后台监控线程"""
        self._monitor_running = True
        self._monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._monitor_thread.start()
    
    def _monitor_loop(self):
        """监控循环 - 检测卡死"""
        while self._monitor_running:
            time.sleep(5)
            if self._monitor_running and self.is_deadlocked():
                idle_secs = time.time() - self._last_log_time
                self._log("DEADLOCK", f"⚠ 卡死警告! 已 {idle_secs:.0f} 秒无日志 (邮箱轮询不受此影响)")
    
    def stop_monitor(self):
        self._monitor_running = False
    
    def get_summary(self) -> dict:
        """获取运行摘要"""
        return {
            "platform": self.platform_name,
            "start_time": datetime.fromtimestamp(self._start_time).isoformat(),
            "elapsed": time.time() - self._start_time,
            "steps": self._step_count,
            "errors": self._error_count,
            "pages_visited": len(self._pages),
            "log_file": str(self.log_file),
        }
    
    def print_summary(self):
        summary = self.get_summary()
        self._log("SUMMARY", f"{'='*50}")
        self._log("SUMMARY", f"运行摘要: {summary['platform']}")
        self._log("SUMMARY", f"  耗时: {summary['elapsed']:.1f}秒")
        self._log("SUMMARY", f"  步骤: {summary['steps']}")
        self._log("SUMMARY", f"  错误: {summary['errors']}")
        self._log("SUMMARY", f"  页面: {summary['pages_visited']}")
        self._log("SUMMARY", f"  日志: {summary['log_file']}")
        self._log("SUMMARY", f"{'='*50}")
