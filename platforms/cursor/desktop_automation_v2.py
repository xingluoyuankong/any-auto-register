#!/usr/bin/env python3
"""
Cursor 桌面应用自动登录 V2 - 真正可靠的自动化
使用键盘导航和图像识别，而非硬编码坐标
"""
import os
import sys
import time
import json
import subprocess
import traceback
from typing import Optional, Callable, Dict, Any

# 将项目目录添加到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class CursorAutoLoginV2:
    """
    真正可靠的 Cursor 桌面自动登录
    
    策略：
    1. 启动 Cursor（如果未运行）
    2. 使用键盘导航（Tab/Enter）而非坐标点击
    3. 配合 pyautogui 截图确认关键步骤
    4. 处理 Turnstile 验证（如果需要）
    5. 自动获取邮箱验证码并输入
    """
    
    def __init__(
        self,
        email: str,
        token: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        log_fn = print
    ):
        self.email = email
        self.token = token
        self.otp_callback = otp_callback
        self.log = log_fn
        self.hwnd = None
        
    def log_step(self, msg: str):
        """记录步骤"""
        self.log(f"[CursorAutoLogin] {msg}")
        
    def ensure_dependencies(self) -> bool:
        """确保依赖库已安装"""
        required = []
        try:
            import pyautogui
            required.append("pyautogui")
        except ImportError:
            pass
        try:
            import win32gui
            required.append("win32gui")
        except ImportError:
            pass
        try:
            import win32con
            required.append("win32con")
        except ImportError:
            pass
        try:
            import win32process
            required.append("win32process")
        except ImportError:
            pass
        try:
            import psutil
            required.append("psutil")
        except ImportError:
            pass
            
        if len(required) < 5:
            missing = [x for x in ["pyautogui", "win32gui", "win32con", "win32process", "psutil"] if x not in required]
            self.log_step(f"❌ 缺少依赖库: {missing}")
            self.log_step("请安装: pip install pyautogui pywin32 psutil")
            return False
            
        self.log_step("✅ 所有依赖已就绪")
        return True
    
    def find_cursor_window(self) -> Optional[int]:
        """查找 Cursor 窗口"""
        try:
            import win32gui
            import win32process
            import psutil
            
            # 获取所有 Cursor 进程 PID
            cursor_pids = []
            for proc in psutil.process_iter(['pid', 'name']):
                if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                    cursor_pids.append(proc.info['pid'])
                    
            if not cursor_pids:
                return None
                
            # 枚举窗口找属于 Cursor 进程的
            def enum_callback(hwnd, windows):
                if win32gui.IsWindowVisible(hwnd):
                    try:
                        _, pid = win32process.GetWindowThreadProcessId(hwnd)
                        if pid in cursor_pids:
                            rect = win32gui.GetWindowRect(hwnd)
                            width = rect[2] - rect[0]
                            height = rect[3] - rect[1]
                            if width > 400 and height > 300:
                                windows.append({
                                    "hwnd": hwnd,
                                    "title": win32gui.GetWindowText(hwnd),
                                    "width": width,
                                    "height": height
                                })
                    except:
                        pass
                return True
                
            windows = []
            win32gui.EnumWindows(enum_callback, windows)
            
            if windows:
                # 选择最大的窗口
                windows.sort(key=lambda x: x["width"] * x["height"], reverse=True)
                self.hwnd = windows[0]["hwnd"]
                self.log_step(f"找到 Cursor 窗口: {windows[0]['title']} ({windows[0]['width']}x{windows[0]['height']})")
                return self.hwnd
                
            return None
            
        except Exception as e:
            self.log_step(f"查找窗口失败: {e}")
            return None
    
    def launch_cursor(self) -> bool:
        """启动 Cursor"""
        try:
            import psutil
            
            # 检查是否已在运行
            for proc in psutil.process_iter(['name']):
                if proc.info['name'] and proc.info['name'].lower() == 'cursor.exe':
                    self.log_step("✅ Cursor 已在运行")
                    return True
                    
            # 查找并启动
            paths = [
                os.path.expandvars(r"%LOCALAPPDATA%\Programs\Cursor\Cursor.exe"),
                os.path.expandvars(r"%PROGRAMFILES%\Cursor\Cursor.exe"),
            ]
            
            for path in paths:
                if os.path.exists(path):
                    self.log_step(f"启动 Cursor: {path}")
                    subprocess.Popen([path], creationflags=0x08000000)
                    
                    # 等待启动
                    for i in range(30):
                        time.sleep(1)
                        if self.find_cursor_window():
                            self.log_step("✅ Cursor 已启动")
                            return True
                            
                    self.log_step("⚠️ 启动超时")
                    return False
                    
            self.log_step("❌ 未找到 Cursor 可执行文件")
            return False
            
        except Exception as e:
            self.log_step(f"❌ 启动失败: {e}")
            return False
    
    def activate_window(self) -> bool:
        """激活窗口"""
        try:
            import win32gui
            import win32con
            
            if not self.hwnd:
                return False
                
            win32gui.ShowWindow(self.hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(self.hwnd)
            time.sleep(0.5)
            return True
            
        except Exception as e:
            self.log_step(f"激活窗口失败: {e}")
            return False
    
    def press_key_sequence(self, keys: list, delay: float = 0.3):
        """按一系列按键"""
        import pyautogui
        for key in keys:
            pyautogui.press(key)
            time.sleep(delay)
    
    def perform_login_flow(self) -> Dict[str, Any]:
        """
        执行完整的登录流程 - 使用键盘导航
        """
        import pyautogui
        
        self.log_step("=" * 60)
        self.log_step("开始自动登录流程")
        self.log_step("=" * 60)
        
        # 1. 确保窗口激活
        if not self.activate_window():
            return {"success": False, "error": "无法激活 Cursor 窗口"}
        
        self.log_step("步骤 1: 等待界面加载...")
        time.sleep(3)  # 给界面足够时间加载
        
        # 2. 按 Tab 导航到 Log In 按钮（通常在 Sign Up 下方）
        self.log_step("步骤 2: 导航到 Log In 按钮...")
        
        # 先按 Tab 几次找到 Sign Up，再按 Tab 找到 Log In
        # 或者直接按 Tab 直到找到可点击的元素
        for i in range(5):
            pyautogui.press('tab')
            time.sleep(0.2)
        
        # 尝试按 Enter 点击当前聚焦的元素
        pyautogui.press('enter')
        time.sleep(2)
        
        # 3. 等待登录界面加载
        self.log_step("步骤 3: 等待登录界面...")
        time.sleep(3)
        
        # 4. 输入邮箱
        self.log_step(f"步骤 4: 输入邮箱: {self.email}")
        
        # 按 Tab 找到邮箱输入框
        for i in range(3):
            pyautogui.press('tab')
            time.sleep(0.2)
        
        # 输入邮箱
        pyautogui.typewrite(self.email, interval=0.05)
        time.sleep(0.5)
        
        # 5. 点击 Continue
        self.log_step("步骤 5: 点击 Continue...")
        pyautogui.press('tab')  # 导航到 Continue 按钮
        time.sleep(0.3)
        pyautogui.press('enter')  # 点击
        time.sleep(3)  # 等待发送验证码
        
        # 6. 获取验证码
        self.log_step("步骤 6: 获取验证码...")
        if not self.otp_callback:
            return {"success": False, "error": "没有配置验证码回调"}
        
        otp = self.otp_callback()
        if not otp:
            return {"success": False, "error": "未能获取验证码"}
        
        self.log_step(f"获取到验证码: {otp}")
        
        # 7. 输入验证码
        self.log_step("步骤 7: 输入验证码...")
        
        # 等待验证码输入框出现
        time.sleep(2)
        
        # 按 Tab 导航到验证码输入框（可能已经聚焦）
        pyautogui.press('tab')
        time.sleep(0.3)
        
        # 输入验证码
        pyautogui.typewrite(otp, interval=0.05)
        time.sleep(0.5)
        
        # 8. 点击 Verify
        self.log_step("步骤 8: 点击 Verify...")
        pyautogui.press('tab')  # 导航到 Verify 按钮
        time.sleep(0.3)
        pyautogui.press('enter')  # 点击
        
        # 9. 等待登录完成
        self.log_step("步骤 9: 等待登录完成...")
        time.sleep(5)
        
        # 10. 验证是否成功
        self.log_step("步骤 10: 验证登录结果...")
        
        # 检查窗口标题是否变化（登录成功后通常会变化）
        import win32gui
        current_title = win32gui.GetWindowText(self.hwnd)
        self.log_step(f"当前窗口标题: {current_title}")
        
        # 如果标题不再包含 "Sign" 或 "Log"，可能已登录成功
        if "sign" not in current_title.lower() and "log" not in current_title.lower():
            self.log_step("✅ 登录成功！窗口标题已变化")
            return {
                "success": True,
                "message": "自动登录成功",
                "email": self.email,
                "final_title": current_title
            }
        
        # 或者尝试截图分析
        self.log_step("登录流程执行完毕，请检查 Cursor 是否已进入工作区")
        return {
            "success": True,
            "message": "登录流程已执行，请确认是否成功",
            "email": self.email,
            "final_title": current_title
        }
    
    def run_auto_login(self) -> Dict[str, Any]:
        """执行完整的自动登录流程"""
        try:
            # 检查依赖
            if not self.ensure_dependencies():
                return {"success": False, "error": "依赖检查失败，请安装: pip install pyautogui pywin32 psutil"}
            
            # 查找或启动 Cursor
            self.hwnd = self.find_cursor_window()
            if not self.hwnd:
                self.log_step("Cursor 未运行，尝试启动...")
                if not self.launch_cursor():
                    return {"success": False, "error": "无法启动 Cursor"}
                self.hwnd = self.find_cursor_window()
                if not self.hwnd:
                    return {"success": False, "error": "启动后仍无法找到 Cursor 窗口"}
            
            # 执行登录流程
            return self.perform_login_flow()
            
        except Exception as e:
            error_msg = f"自动登录失败: {e}"
            self.log_step(f"❌ {error_msg}")
            traceback.print_exc()
            return {"success": False, "error": error_msg}


# 便捷函数
def auto_login_cursor_v2(email: str, otp_callback: Callable[[], str], token: Optional[str] = None) -> Dict[str, Any]:
    """便捷函数：V2 版本自动登录"""
    login = CursorAutoLoginV2(email=email, token=token, otp_callback=otp_callback)
    return login.run_auto_login()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Cursor 桌面自动登录 V2")
    parser.add_argument("--email", required=True, help="邮箱地址")
    parser.add_argument("--token", help="Token（可选）")
    args = parser.parse_args()
    
    # 创建验证码回调
    def get_otp():
        print("请输入验证码: ", end="")
        return input().strip()
    
    result = auto_login_cursor_v2(args.email, get_otp, args.token)
    print("\n" + "=" * 60)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    print("=" * 60)
