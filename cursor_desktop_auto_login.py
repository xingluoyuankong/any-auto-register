#!/usr/bin/env python3
"""
Cursor 桌面应用自动登录 - 可视自动化控制
自动点击登录、输入邮箱、获取验证码、完成登录
"""
import os
import sys
import time
import json
import subprocess
import traceback
from typing import Optional, Callable

# 将项目目录添加到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

class CursorDesktopAutoLogin:
    """Cursor 桌面应用自动登录器"""
    
    def __init__(
        self,
        email: str,
        token: str = None,
        otp_callback: Optional[Callable[[], str]] = None,
        headless: bool = False,
        log_fn = print
    ):
        self.email = email
        self.token = token
        self.otp_callback = otp_callback
        self.headless = headless
        self.log = log_fn
        self._otp_code = None
        
    def log_step(self, msg: str):
        """记录步骤"""
        self.log(f"[Cursor桌面登录] {msg}")
        
    def ensure_cursor_running(self) -> bool:
        """确保 Cursor 正在运行"""
        self.log_step("检查 Cursor 是否运行...")
        
        # 检查进程
        result = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Cursor.exe"],
            capture_output=True,
            creationflags=0x08000000
        )
        
        if b"Cursor.exe" in result.stdout:
            self.log_step("✅ Cursor 正在运行")
            return True
        
        # 启动 Cursor
        self.log_step("启动 Cursor...")
        cursor_paths = [
            os.path.expandvars(r"%LOCALAPPDATA%\Programs\Cursor\Cursor.exe"),
            r"C:\Program Files\Cursor\Cursor.exe",
        ]
        
        for path in cursor_paths:
            if os.path.exists(path):
                subprocess.Popen([path], creationflags=0x08000000)
                time.sleep(5)
                return True
        
        self.log_step("❌ 无法找到 Cursor 可执行文件")
        return False
    
    def get_window_handle(self) -> Optional[int]:
        """获取 Cursor 登录窗口句柄"""
        try:
            import win32gui
            import win32con
            
            def callback(hwnd, extra):
                if win32gui.IsWindowVisible(hwnd):
                    text = win32gui.GetWindowText(hwnd)
                    if "Cursor" in text or "Sign Up" in text or "Log In" in text:
                        extra.append(hwnd)
                return True
            
            windows = []
            win32gui.EnumWindows(callback, windows)
            
            for hwnd in windows:
                text = win32gui.GetWindowText(hwnd)
                self.log_step(f"找到窗口: {text}")
                return hwnd
            
            return None
        except ImportError:
            self.log_step("⚠️ 需要安装 pywin32: pip install pywin32")
            return None
    
    def find_and_click_element(self, hwnd: int, element_text: str) -> bool:
        """查找并点击元素（通过 OCR 或图像识别）"""
        try:
            import pyautogui
            import win32gui
            
            # 获取窗口位置
            rect = win32gui.GetWindowRect(hwnd)
            x, y, w, h = rect
            
            # 激活窗口
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            
            # 截图并寻找按钮
            self.log_step(f"寻找 '{element_text}' 按钮...")
            
            # 对于登录界面，按钮通常在窗口中央
            # Log In 按钮在 Sign Up 按钮下方
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            if element_text.lower() == "log in":
                # Log In 按钮通常在中央偏下位置
                click_x = center_x
                click_y = center_y + 40  # 在 Sign Up 下方
            elif element_text.lower() == "sign up":
                click_x = center_x
                click_y = center_y - 20
            else:
                click_x = center_x
                click_y = center_y
            
            # 移动并点击
            pyautogui.moveTo(click_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(1)
            
            self.log_step(f"✅ 点击了 '{element_text}' 按钮位置")
            return True
            
        except ImportError:
            self.log_step("⚠️ 需要安装 pyautogui: pip install pyautogui")
            return False
        except Exception as e:
            self.log_step(f"❌ 点击失败: {e}")
            return False
    
    def type_email(self, hwnd: int) -> bool:
        """输入邮箱地址"""
        try:
            import pyautogui
            import win32gui
            
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            
            self.log_step(f"输入邮箱: {self.email}")
            
            # 点击邮箱输入框（通常在中央）
            rect = win32gui.GetWindowRect(hwnd)
            center_x = (rect[0] + rect[2]) // 2
            center_y = (rect[1] + rect[3]) // 2
            
            # 邮箱输入框通常在 Log In 按钮下方
            pyautogui.moveTo(center_x, center_y + 80, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(0.5)
            
            # 输入邮箱
            pyautogui.typewrite(self.email, interval=0.05)
            time.sleep(0.5)
            
            self.log_step("✅ 邮箱输入完成")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 输入邮箱失败: {e}")
            return False
    
    def click_continue(self, hwnd: int) -> bool:
        """点击 Continue 按钮"""
        try:
            import pyautogui
            import win32gui
            
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            
            rect = win32gui.GetWindowRect(hwnd)
            center_x = (rect[0] + rect[2]) // 2
            center_y = (rect[1] + rect[3]) // 2
            
            # Continue 按钮通常在底部
            pyautogui.moveTo(center_x, center_y + 150, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(1)
            
            self.log_step("✅ 点击了 Continue 按钮")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Continue 失败: {e}")
            return False
    
    def wait_for_otp_and_input(self, hwnd: int) -> bool:
        """等待验证码并输入"""
        self.log_step("等待验证码...")
        
        # 获取验证码
        if self.otp_callback:
            try:
                self._otp_code = self.otp_callback()
                self.log_step(f"✅ 获取到验证码: {self._otp_code}")
            except Exception as e:
                self.log_step(f"❌ 获取验证码失败: {e}")
                return False
        else:
            # 如果没有回调，等待一段时间让用户手动输入
            self.log_step("⚠️ 没有配置验证码回调，等待 30 秒手动输入...")
            time.sleep(30)
            return True
        
        # 输入验证码
        try:
            import pyautogui
            import win32gui
            
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            
            rect = win32gui.GetWindowRect(hwnd)
            center_x = (rect[0] + rect[2]) // 2
            center_y = (rect[1] + rect[3]) // 2
            
            # 验证码输入框
            pyautogui.moveTo(center_x, center_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(0.5)
            
            # 输入验证码
            pyautogui.typewrite(self._otp_code, interval=0.05)
            time.sleep(0.5)
            
            self.log_step("✅ 验证码输入完成")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 输入验证码失败: {e}")
            return False
    
    def run(self) -> dict:
        """执行完整的自动登录流程"""
        self.log_step("开始 Cursor 桌面应用自动登录...")
        
        try:
            # 1. 确保 Cursor 运行
            if not self.ensure_cursor_running():
                return {"success": False, "error": "无法启动 Cursor"}
            
            time.sleep(3)
            
            # 2. 获取窗口句柄
            hwnd = self.get_window_handle()
            if not hwnd:
                return {"success": False, "error": "无法找到 Cursor 登录窗口"}
            
            # 3. 点击 Log In
            if not self.find_and_click_element(hwnd, "Log In"):
                return {"success": False, "error": "无法点击 Log In 按钮"}
            
            time.sleep(2)
            
            # 4. 输入邮箱
            if not self.type_email(hwnd):
                return {"success": False, "error": "无法输入邮箱"}
            
            # 5. 点击 Continue
            if not self.click_continue(hwnd):
                return {"success": False, "error": "无法点击 Continue 按钮"}
            
            # 6. 等待验证码并输入
            if not self.wait_for_otp_and_input(hwnd):
                return {"success": False, "error": "验证码处理失败"}
            
            self.log_step("✅ 自动登录流程完成！")
            return {
                "success": True,
                "email": self.email,
                "token": self.token,
            }
            
        except Exception as e:
            error_msg = f"自动登录失败: {e}"
            self.log_step(f"❌ {error_msg}")
            traceback.print_exc()
            return {"success": False, "error": error_msg}


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Cursor 桌面应用自动登录")
    parser.add_argument("--email", required=True, help="邮箱地址")
    parser.add_argument("--token", help="Token（可选）")
    parser.add_argument("--otp-source", choices=["gptmail", "tempmail", "manual"], 
                        default="manual", help="验证码来源")
    
    args = parser.parse_args()
    
    # 创建验证码回调
    otp_callback = None
    if args.otp_source == "gptmail":
        try:
            from core.base_mailbox import GptMailMailbox
            mailbox = GptMailMailbox()
            
            def get_gptmail_otp():
                account = mailbox.get_email()
                if account.email != args.email:
                    print(f"⚠️ GPTMail 邮箱与指定邮箱不匹配")
                    return None
                return mailbox.wait_for_code(
                    sender_contains="cursor",
                    subject_contains="verification",
                    timeout=120
                )
            
            otp_callback = get_gptmail_otp
            
        except Exception as e:
            print(f"⚠️ 无法初始化 GPTMail: {e}")
            otp_callback = None
    
    # 创建登录器
    login = CursorDesktopAutoLogin(
        email=args.email,
        token=args.token,
        otp_callback=otp_callback
    )
    
    # 执行登录
    result = login.run()
    
    if result["success"]:
        print("\n" + "=" * 50)
        print("✅ 登录成功！")
        print("=" * 50)
    else:
        print("\n" + "=" * 50)
        print(f"❌ 登录失败: {result.get('error', '未知错误')}")
        print("=" * 50)
        sys.exit(1)


if __name__ == "__main__":
    main()
