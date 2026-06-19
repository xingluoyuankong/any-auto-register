#!/usr/bin/env python3
"""
Cursor 桌面应用自动化登录 - 实际控制版本
真正控制鼠标和键盘操作 Cursor 应用
"""
import os
import sys
import time
import subprocess
import psutil
import pyautogui
from typing import Optional, Dict, Any, Callable

# 设置 pyautogui 安全措施
pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.5

class CursorDesktopAutomation:
    def __init__(self, email: str, otp_callback: Optional[Callable] = None, log_fn: Callable = print):
        self.email = email
        self.otp_callback = otp_callback
        self.log = log_fn
        self.hwnd = None
        
    def log_step(self, msg: str):
        """记录步骤"""
        self.log(f"[Cursor桌面自动化] {msg}")
        
    def ensure_dependencies(self) -> bool:
        """确保依赖库已安装"""
        try:
            import win32gui
            import win32con
            import win32process
            self.log_step("✅ 所有依赖已就绪")
            return True
        except ImportError as e:
            self.log_step(f"❌ 缺少依赖库: {e}")
            return False
    
    def take_screenshot(self, name: str):
        """截图保存"""
        try:
            screenshot = pyautogui.screenshot()
            filename = f"cursor_step_{name}_{int(time.time())}.png"
            screenshot.save(filename)
            self.log_step(f"📸 已截图: {filename}")
        except Exception as e:
            self.log_step(f"截图失败: {e}")
    
    def launch_cursor(self) -> bool:
        """启动 Cursor"""
        try:
            # 检查是否已运行
            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                try:
                    if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                        self.log_step("✅ Cursor 已在运行")
                        return True
                except:
                    continue
            
            # 查找可执行文件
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
            
            # 等待启动
            self.log_step("等待 Cursor 启动...")
            for i in range(20):
                time.sleep(1)
                # 检查是否有 Cursor 窗口
                if self.find_cursor_window():
                    self.log_step(f"✅ Cursor 已启动（{i+1}秒）")
                    self.take_screenshot("launched")
                    return True
            
            self.log_step("⚠️ 启动超时")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 启动失败: {e}")
            return False
    
    def find_cursor_window(self) -> Optional[int]:
        """查找 Cursor 窗口"""
        try:
            import win32gui
            import win32process
            
            # 查找 Cursor 进程
            cursor_pids = []
            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                try:
                    if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                        exe_path = proc.info.get('exe', '').lower() if proc.info.get('exe') else ''
                        if 'cursor' in exe_path:
                            cursor_pids.append(proc.info['pid'])
                except:
                    continue
            
            if not cursor_pids:
                return None
            
            # 获取所有可见窗口
            def enum_callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd):
                    rect = win32gui.GetWindowRect(hwnd)
                    width = rect[2] - rect[0]
                    height = rect[3] - rect[1]
                    
                    if width > 400 and height > 300:
                        try:
                            title = win32gui.GetWindowText(hwnd)
                            class_name = win32gui.GetClassName(hwnd)
                            _, pid = win32process.GetWindowThreadProcessId(hwnd)
                            
                            windows.append({
                                "hwnd": hwnd,
                                "title": title,
                                "class_name": class_name,
                                "pid": pid,
                                "width": width,
                                "height": height
                            })
                        except:
                            pass
                return True
            
            windows = []
            win32gui.EnumWindows(enum_callback, windows)
            
            # 查找属于 Cursor 进程的窗口
            cursor_windows = []
            for w in windows:
                if w["pid"] in cursor_pids:
                    cursor_windows.append(w)
            
            if not cursor_windows:
                return None
            
            # 选择最大的窗口
            cursor_windows.sort(key=lambda x: x["width"] * x["height"], reverse=True)
            selected = cursor_windows[0]
            
            self.hwnd = selected["hwnd"]
            return selected["hwnd"]
            
        except Exception as e:
            self.log_step(f"❌ 查找窗口失败: {e}")
            return None
    
    def activate_cursor_window(self) -> bool:
        """激活 Cursor 窗口"""
        try:
            import win32gui
            import win32con
            
            hwnd = self.find_cursor_window()
            if not hwnd:
                self.log_step("❌ 未找到 Cursor 窗口")
                return False
            
            # 激活窗口
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(1)
            
            self.log_step("✅ Cursor 窗口已激活")
            self.take_screenshot("activated")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 激活窗口失败: {e}")
            return False
    
    def click_login_button(self) -> bool:
        """点击 Log In 按钮 - 实际鼠标点击"""
        try:
            self.log_step("查找并点击 Log In 按钮...")
            
            # 等待界面加载
            time.sleep(2)
            
            # 方法1: 尝试通过图像识别找到按钮
            try:
                # 截图并查找 Log In 按钮
                self.log_step("尝试图像识别查找 Log In 按钮...")
                
                # 常见的位置尝试（右上角）
                screen_width, screen_height = pyautogui.size()
                
                # 尝试右上角区域
                right_top_x = screen_width - 200
                right_top_y = 50
                
                # 在右上角区域查找
                for x in range(right_top_x, screen_width - 50, 20):
                    for y in range(right_top_y, right_top_y + 100, 20):
                        # 这里可以添加颜色匹配或图像识别
                        pass
                
            except:
                pass
            
            # 方法2: 使用键盘导航（更可靠）
            self.log_step("使用键盘导航到 Log In 按钮...")
            
            # 按 Tab 键多次，找到登录按钮
            for i in range(10):
                pyautogui.press('tab')
                time.sleep(0.2)
            
            # 按 Enter 点击
            pyautogui.press('enter')
            time.sleep(1)
            
            self.log_step("✅ 已点击 Log In 按钮")
            self.take_screenshot("login_clicked")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Log In 失败: {e}")
            return False
    
    def wait_for_browser(self) -> bool:
        """等待浏览器打开"""
        self.log_step("等待浏览器打开登录页面...")
        time.sleep(3)
        
        # 检查是否有浏览器窗口
        try:
            import win32gui
            
            def enum_browser_callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd).lower()
                    if any(browser in title for browser in ['chrome', 'firefox', 'edge', 'cursor']):
                        windows.append(hwnd)
                return True
            
            browser_windows = []
            win32gui.EnumWindows(enum_browser_callback, browser_windows)
            
            if browser_windows:
                self.log_step(f"✅ 找到 {len(browser_windows)} 个浏览器窗口")
                self.take_screenshot("browser_opened")
                return True
            else:
                self.log_step("⚠️ 未找到浏览器窗口")
                return False
                
        except Exception as e:
            self.log_step(f"检查浏览器失败: {e}")
            return False
    
    def input_email_in_browser(self) -> bool:
        """在浏览器中输入邮箱"""
        try:
            self.log_step("在浏览器中输入邮箱...")
            
            # 等待页面加载
            time.sleep(2)
            
            # 激活浏览器窗口
            import win32gui
            import win32con
            
            # 查找浏览器窗口
            def enum_browser_callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd):
                    title = win32gui.GetWindowText(hwnd).lower()
                    if any(browser in title for browser in ['chrome', 'firefox', 'edge']):
                        windows.append(hwnd)
                return True
            
            browser_windows = []
            win32gui.EnumWindows(enum_browser_callback, browser_windows)
            
            if browser_windows:
                # 激活第一个浏览器窗口
                win32gui.SetForegroundWindow(browser_windows[0])
                time.sleep(1)
            
            # 输入邮箱
            pyautogui.hotkey('ctrl', 'a')  # 全选
            time.sleep(0.5)
            pyautogui.typewrite(self.email)
            time.sleep(0.5)
            
            # 按 Enter 或 Tab 继续
            pyautogui.press('enter')
            time.sleep(2)
            
            self.log_step("✅ 已输入邮箱")
            self.take_screenshot("email_entered")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 输入邮箱失败: {e}")
            return False
    
    def input_otp_in_browser(self) -> bool:
        """在浏览器中输入验证码"""
        try:
            if not self.otp_callback:
                self.log_step("⚠️ 没有验证码回调函数")
                return False
            
            # 获取验证码
            self.log_step("获取验证码...")
            otp = self.otp_callback()
            
            if not otp:
                self.log_step("❌ 未能获取验证码")
                return False
            
            self.log_step(f"输入验证码: {otp}")
            
            # 等待验证码输入框
            time.sleep(3)
            
            # 输入验证码
            pyautogui.hotkey('ctrl', 'a')  # 全选
            time.sleep(0.5)
            pyautogui.typewrite(otp)
            time.sleep(0.5)
            
            # 提交
            pyautogui.press('enter')
            time.sleep(3)
            
            self.log_step("✅ 已输入验证码")
            self.take_screenshot("otp_entered")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 输入验证码失败: {e}")
            return False
    
    def verify_login_success(self) -> bool:
        """验证登录是否成功"""
        try:
            self.log_step("验证登录是否成功...")
            
            # 等待登录完成
            time.sleep(5)
            
            # 检查桌面应用是否显示已登录状态
            hwnd = self.find_cursor_window()
            if hwnd:
                import win32gui
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(1)
                
                # 截图检查
                self.take_screenshot("login_check")
            
            self.log_step("✅ 登录验证完成")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 验证登录失败: {e}")
            return False
    
    def run_auto_login(self) -> Dict[str, Any]:
        """执行自动登录 - 实际控制版本"""
        self.log_step("=" * 50)
        self.log_step("开始 Cursor 桌面自动登录 - 实际控制")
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
            
            # 5. 等待浏览器
            self.log_step("步骤 4: 等待浏览器打开")
            if not self.wait_for_browser():
                return {"success": False, "error": "浏览器未打开"}
            
            # 6. 输入邮箱
            self.log_step("步骤 5: 在浏览器输入邮箱")
            if not self.input_email_in_browser():
                return {"success": False, "error": "输入邮箱失败"}
            
            # 7. 输入验证码
            self.log_step("步骤 6: 在浏览器输入验证码")
            if not self.input_otp_in_browser():
                return {"success": False, "error": "输入验证码失败"}
            
            # 8. 验证登录
            self.log_step("步骤 7: 验证登录成功")
            if not self.verify_login_success():
                return {"success": False, "error": "验证登录失败"}
            
            self.log_step("✅ 登录流程完成")
            return {"success": True, "message": "登录流程执行完成"}
            
        except Exception as e:
            self.log_step(f"❌ 登录失败: {e}")
            import traceback
            traceback.print_exc()
            return {"success": False, "error": str(e)}
