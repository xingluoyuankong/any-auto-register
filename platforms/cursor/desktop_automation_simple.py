#!/usr/bin/env python3
"""
Cursor 桌面应用自动化登录 - 简单版本
基于真实流程：启动 Cursor -> 点击 Log In -> 跳转浏览器 -> 网页登录
"""
import os
import sys
import time
import subprocess
import psutil
import webbrowser
from typing import Optional, Dict, Any, Callable

class CursorDesktopAutomation:
    def __init__(self, email: str, otp_callback: Optional[Callable] = None, log_fn: Callable = print):
        self.email = email
        self.otp_callback = otp_callback
        self.log = log_fn
        
    def log_step(self, msg: str):
        """记录步骤"""
        self.log(f"[Cursor桌面自动化] {msg}")
        
    def ensure_dependencies(self) -> bool:
        """确保依赖库已安装"""
        try:
            import pyautogui
            import win32gui
            import win32con
            import win32process
            self.log_step("✅ 所有依赖已就绪")
            return True
        except ImportError as e:
            self.log_step(f"❌ 缺少依赖库: {e}")
            return False
    
    def find_cursor_process(self) -> bool:
        """检查 Cursor 是否正在运行"""
        for proc in psutil.process_iter(['pid', 'name', 'exe']):
            try:
                if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                    exe_path = proc.info.get('exe', '').lower() if proc.info.get('exe') else ''
                    if 'cursor' in exe_path:
                        return True
            except:
                continue
        return False
    
    def launch_cursor(self) -> bool:
        """启动 Cursor"""
        try:
            if self.find_cursor_process():
                self.log_step("✅ Cursor 已在运行")
                return True
            
            # 查找 Cursor 可执行文件
            paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Cursor\Cursor.exe"),
                os.path.expandvars(r"%PROGRAMFILES%\Cursor\Cursor.exe"),
                os.path.expandvars(r"%PROGRAMFILES(X86)%\Cursor\Cursor.exe"),
            ]
            
            cursor_exe = None
            for path in paths:
                if os.path.exists(path):
                    cursor_exe = path
                    break
            
            if not cursor_exe:
                self.log_step("❌ 未找到 Cursor 可执行文件")
                return False
            
            self.log_step(f"启动 Cursor: {cursor_exe}")
            subprocess.Popen([cursor_exe])
            
            # 等待启动和窗口创建
            self.log_step("等待 Cursor 进程启动和窗口创建...")
            for i in range(20):  # 增加等待时间
                time.sleep(1)
                if self.find_cursor_process():
                    self.log_step(f"✅ Cursor 进程已启动（{i+1}秒）")
                    # 额外等待窗口创建
                    time.sleep(3)
                    return True
            
            self.log_step("⚠️ 启动超时，但继续尝试")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 启动失败: {e}")
            return False
    
    def activate_cursor_window(self) -> bool:
        """激活 Cursor 窗口"""
        try:
            import win32gui
            import win32con
            import win32process
            
            # 等待一下确保窗口已经创建
            time.sleep(2)
            
            # 查找 Cursor 窗口
            def enum_callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd):
                    try:
                        title = win32gui.GetWindowText(hwnd)
                        rect = win32gui.GetWindowRect(hwnd)
                        width = rect[2] - rect[0]
                        height = rect[3] - rect[1]
                        
                        # 检查窗口大小（避免小窗口）
                        if width > 200 and height > 150:
                            _, pid = win32process.GetWindowThreadProcessId(hwnd)
                            proc = psutil.Process(pid)
                            if proc.name().lower() == 'cursor.exe':
                                windows.append({
                                    "hwnd": hwnd,
                                    "title": title,
                                    "width": width,
                                    "height": height
                                })
                    except:
                        pass
                return True
            
            windows = []
            win32gui.EnumWindows(enum_callback, windows)
            
            if not windows:
                self.log_step("❌ 未找到 Cursor 窗口")
                # 列出所有可见窗口用于调试
                self.log_step("所有可见窗口:")
                def debug_callback(hwnd, titles):
                    if win32gui.IsWindowVisible(hwnd):
                        try:
                            title = win32gui.GetWindowText(hwnd)
                            if title:
                                titles.append(title)
                        except:
                            pass
                    return True
                
                titles = []
                win32gui.EnumWindows(debug_callback, titles)
                for title in titles[:10]:
                    self.log_step(f"  - {title}")
                return False
            
            # 选择最大的窗口
            windows.sort(key=lambda x: x["width"] * x["height"], reverse=True)
            selected = windows[0]
            
            self.log_step(f"找到 Cursor 窗口: '{selected['title']}' ({selected['width']}x{selected['height']})")
            
            # 多种方法激活窗口
            hwnd = selected["hwnd"]
            
            # 方法1: 显示并恢复窗口
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            time.sleep(0.5)
            
            # 方法2: 置顶窗口
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            
            # 方法3: 强制激活
            try:
                win32gui.BringWindowToTop(hwnd)
                win32gui.SetFocus(hwnd)
            except:
                pass
            
            time.sleep(1)
            
            # 验证窗口是否真的被激活
            foreground_hwnd = win32gui.GetForegroundWindow()
            if foreground_hwnd == hwnd:
                self.log_step("✅ Cursor 窗口已激活")
                return True
            else:
                self.log_step("⚠️ 窗口激活可能失败，但继续执行")
                return True
                
        except Exception as e:
            self.log_step(f"❌ 激活窗口失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def click_login_button(self) -> bool:
        """点击 Log In 按钮"""
        try:
            import pyautogui
            
            self.log_step("查找并点击 Log In 按钮...")
            time.sleep(2)
            
            # 使用键盘导航找到 Log In 按钮
            for i in range(10):
                pyautogui.press('tab')
                time.sleep(0.2)
            
            # 按 Enter 点击
            pyautogui.press('enter')
            time.sleep(2)
            
            self.log_step("✅ 已点击 Log In 按钮")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Log In 失败: {e}")
            return False
    
    def open_browser_login(self) -> bool:
        """打开浏览器登录页面"""
        try:
            self.log_step("打开浏览器登录页面...")
            
            # 直接打开 Cursor 登录页面
            login_url = "https://cursor.com/login"
            webbrowser.open(login_url)
            time.sleep(3)
            
            self.log_step("✅ 已打开浏览器登录页面")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 打开浏览器失败: {e}")
            return False
    
    def wait_for_manual_login(self) -> bool:
        """等待手动完成登录"""
        try:
            self.log_step("请在浏览器中完成登录:")
            self.log_step(f"1. 输入邮箱: {self.email}")
            self.log_step("2. 点击 Continue")
            self.log_step("3. 输入验证码")
            
            # 如果有验证码回调，尝试获取
            if self.otp_callback:
                try:
                    self.log_step("获取验证码...")
                    otp = self.otp_callback()
                    if otp:
                        self.log_step(f"验证码: {otp}")
                except Exception as e:
                    self.log_step(f"获取验证码失败: {e}")
            
            # 等待用户完成登录
            self.log_step("等待登录完成（30秒）...")
            time.sleep(30)
            
            self.log_step("✅ 假设登录已完成")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 等待登录失败: {e}")
            return False
    
    def run_auto_login(self) -> Dict[str, Any]:
        """执行自动登录"""
        self.log_step("=" * 50)
        self.log_step("开始 Cursor 桌面自动登录")
        self.log_step("=" * 50)
        
        try:
            # 1. 检查依赖
            if not self.ensure_dependencies():
                return {"success": False, "error": "依赖检查失败"}
            
            # 2. 启动 Cursor
            self.log_step("步骤 1: 启动 Cursor")
            if not self.launch_cursor():
                return {"success": False, "error": "无法启动 Cursor"}
            
            # 3. 激活窗口
            self.log_step("步骤 2: 激活 Cursor 窗口")
            if not self.activate_cursor_window():
                return {"success": False, "error": "无法激活 Cursor 窗口"}
            
            # 4. 点击 Log In
            self.log_step("步骤 3: 点击 Log In 按钮")
            if not self.click_login_button():
                return {"success": False, "error": "点击 Log In 失败"}
            
            # 5. 打开浏览器登录
            self.log_step("步骤 4: 打开浏览器登录")
            if not self.open_browser_login():
                return {"success": False, "error": "无法打开浏览器登录"}
            
            # 6. 等待手动完成登录
            self.log_step("步骤 5: 等待完成登录")
            if not self.wait_for_manual_login():
                return {"success": False, "error": "登录超时"}
            
            self.log_step("✅ 登录流程完成")
            return {"success": True, "message": "登录流程执行完成"}
            
        except Exception as e:
            self.log_step(f"❌ 登录失败: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
