#!/usr/bin/env python3
"""
Cursor 桌面应用自动化登录
自动检测窗口、点击登录、输入邮箱、获取验证码、完成登录
"""
import os
import sys
import time
import json
import subprocess
import traceback
from typing import Optional, Callable, Tuple

# 将项目目录添加到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


class CursorDesktopAutomation:
    """Cursor 桌面应用自动化控制器"""
    
    def __init__(
        self,
        email: str,
        otp_callback: Optional[Callable[[], str]] = None,
        log_fn = print
    ):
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
            import pyautogui
            import win32gui
            import win32con
            return True
        except ImportError as e:
            self.log_step(f"⚠️ 需要安装依赖库: pip install pyautogui pywin32")
            self.log_step(f"   缺少的模块: {e}")
            return False
    
    def find_cursor_window(self) -> Optional[int]:
        """查找 Cursor 登录窗口"""
        try:
            import win32gui
            import win32con
            import win32process
            import psutil

            # 首先通过进程名查找 Cursor 进程
            cursor_pids = []
            try:
                for proc in psutil.process_iter(['pid', 'name']):
                    if proc.info['name'] and 'cursor' in proc.info['name'].lower():
                        cursor_pids.append(proc.info['pid'])
                        self.log_step(f"找到 Cursor 进程: PID={proc.info['pid']}, Name={proc.info['name']}")
            except Exception as e:
                self.log_step(f"psutil 查找进程失败: {e}")

            def enum_windows_callback(hwnd, extra):
                try:
                    if win32gui.IsWindowVisible(hwnd):
                        text = win32gui.GetWindowText(hwnd)
                        class_name = win32gui.GetClassName(hwnd)
                        rect = win32gui.GetWindowRect(hwnd)
                        width = rect[2] - rect[0]
                        height = rect[3] - rect[1]

                        # 获取窗口所属进程ID
                        try:
                            _, pid = win32process.GetWindowThreadProcessId(hwnd)
                        except:
                            pid = 0

                        # 记录所有可见窗口（包括空标题）
                        if width > 100 and height > 100:
                            extra.append({
                                "hwnd": hwnd,
                                "text": text,
                                "class_name": class_name,
                                "rect": rect,
                                "width": width,
                                "height": height,
                                "pid": pid
                            })
                except:
                    pass
                return True

            windows = []
            win32gui.EnumWindows(enum_windows_callback, windows)

            self.log_step(f"共找到 {len(windows)} 个可见窗口")

            # 方法1: 通过进程PID匹配（最可靠）
            if cursor_pids:
                for w in windows:
                    if w["pid"] in cursor_pids:
                        self.log_step(f"✅ 通过PID匹配到 Cursor 窗口: '{w['text']}' (PID: {w['pid']})")
                        self.hwnd = w["hwnd"]
                        return w["hwnd"]

            # 方法2: 通过窗口标题匹配
            for w in windows:
                text_lower = w["text"].lower()
                if "cursor" in text_lower:
                    self.log_step(f"✅ 通过标题匹配到 Cursor 窗口: '{w['text']}'")
                    self.hwnd = w["hwnd"]
                    return w["hwnd"]

            # 方法3: 通过类名匹配（Electron应用常用 Chrome_WidgetWin 或 Chrome_Window）
            for w in windows:
                class_lower = w["class_name"].lower()
                if "chrome_widget" in class_lower or "chrome_window" in class_lower:
                    # 检查是否是 Cursor（通过大小判断，Cursor 通常较大）
                    if w["width"] > 600 and w["height"] > 400:
                        self.log_step(f"✅ 通过类名匹配到 Electron 窗口: '{w['text']}' (Class: {w['class_name']})")
                        self.hwnd = w["hwnd"]
                        return w["hwnd"]

            # 方法4: 如果上述都失败，选择最大的 Chrome 类窗口
            chrome_windows = [w for w in windows if "chrome" in w["class_name"].lower()]
            if chrome_windows:
                selected = max(chrome_windows, key=lambda x: x["width"] * x["height"])
                self.log_step(f"✅ 选择最大 Chrome 窗口: '{selected['text']}' (Size: {selected['width']}x{selected['height']})")
                self.hwnd = selected["hwnd"]
                return selected["hwnd"]

            # 如果没有找到，列出所有窗口供参考
            self.log_step("⚠️ 未找到 Cursor 窗口，列出所有可见窗口:")
            for i, w in enumerate(windows[:20]):
                self.log_step(f"  [{i}] '{w['text']}' (Class: {w['class_name']}, PID: {w['pid']}, Size: {w['width']}x{w['height']})")

            return None

        except Exception as e:
            self.log_step(f"❌ 查找窗口失败: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def activate_window(self, hwnd: int) -> bool:
        """激活窗口"""
        try:
            import win32gui
            import win32con
            
            # 激活窗口
            win32gui.ShowWindow(hwnd, win32con.SW_NORMAL)
            win32gui.SetForegroundWindow(hwnd)
            time.sleep(0.5)
            return True
        except Exception as e:
            self.log_step(f"⚠️ 激活窗口失败: {e}")
            return False
    
    def get_window_rect(self, hwnd: int) -> Tuple[int, int, int, int]:
        """获取窗口位置和大小"""
        try:
            import win32gui
            return win32gui.GetWindowRect(hwnd)
        except:
            return (0, 0, 800, 600)
    
    def click_log_in_button(self, hwnd: int) -> bool:
        """点击 Log In 按钮"""
        try:
            import pyautogui
            
            self.activate_window(hwnd)
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            # 计算窗口中心
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step("点击 Log In 按钮...")
            
            # Log In 按钮通常在 Sign Up 下方（约 50 像素）
            # 先尝试点击 Sign Up 下方的位置
            click_x = center_x
            click_y = center_y + 50  # Log In 在 Sign Up 下方
            
            pyautogui.moveTo(click_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(1)
            
            self.log_step("✅ 已点击 Log In 按钮位置")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Log In 失败: {e}")
            return False
    
    def click_sign_up_with_email(self, hwnd: int) -> bool:
        """点击 'Continue with Email' 或类似按钮"""
        try:
            import pyautogui
            
            self.activate_window(hwnd)
            time.sleep(1)  # 等待页面加载
            
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step("寻找邮箱登录选项...")
            
            # 尝试点击 "Continue with Email" 按钮（通常在中央偏下）
            click_y = center_y + 100
            
            pyautogui.moveTo(center_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(1)
            
            self.log_step("✅ 已点击邮箱登录选项")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击邮箱选项失败: {e}")
            return False
    
    def input_email(self, hwnd: int) -> bool:
        """输入邮箱地址"""
        try:
            import pyautogui
            
            self.activate_window(hwnd)
            time.sleep(0.5)
            
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step(f"输入邮箱: {self.email}")
            
            # 邮箱输入框通常在中央
            click_y = center_y + 20
            
            pyautogui.moveTo(center_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(0.5)
            
            # 清空现有内容并输入
            pyautogui.hotkey('ctrl', 'a')
            time.sleep(0.2)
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
            
            self.activate_window(hwnd)
            time.sleep(0.5)
            
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step("点击 Continue 按钮...")
            
            # Continue 按钮通常在底部
            click_y = center_y + 150
            
            pyautogui.moveTo(center_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(2)  # 等待验证码邮件发送
            
            self.log_step("✅ 已点击 Continue")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Continue 失败: {e}")
            return False
    
    def wait_and_get_otp(self) -> Optional[str]:
        """等待并获取验证码"""
        self.log_step("等待验证码（最多 60 秒）...")
        
        if not self.otp_callback:
            self.log_step("⚠️ 没有配置验证码回调，等待 30 秒手动输入...")
            time.sleep(30)
            return None
        
        try:
            start_time = time.time()
            while time.time() - start_time < 60:
                try:
                    code = self.otp_callback()
                    if code:
                        self.log_step(f"✅ 获取到验证码: {code}")
                        return code
                except Exception as e:
                    self.log_step(f"获取验证码出错: {e}")
                
                time.sleep(3)
            
            self.log_step("❌ 等待验证码超时")
            return None
            
        except Exception as e:
            self.log_step(f"❌ 获取验证码失败: {e}")
            return None
    
    def input_otp(self, hwnd: int, otp: str) -> bool:
        """输入验证码"""
        try:
            import pyautogui
            
            self.activate_window(hwnd)
            time.sleep(0.5)
            
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step(f"输入验证码: {otp}")
            
            # 验证码输入框通常在中央
            click_y = center_y
            
            pyautogui.moveTo(center_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(0.5)
            
            # 输入验证码
            pyautogui.typewrite(otp, interval=0.05)
            time.sleep(0.5)
            
            self.log_step("✅ 验证码输入完成")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 输入验证码失败: {e}")
            return False
    
    def click_verify(self, hwnd: int) -> bool:
        """点击 Verify 按钮"""
        try:
            import pyautogui
            
            self.activate_window(hwnd)
            time.sleep(0.5)
            
            rect = self.get_window_rect(hwnd)
            x, y, w, h = rect
            
            center_x = (x + w) // 2
            center_y = (y + h) // 2
            
            self.log_step("点击 Verify 按钮...")
            
            # Verify 按钮通常在验证码下方
            click_y = center_y + 80
            
            pyautogui.moveTo(center_x, click_y, duration=0.5)
            time.sleep(0.3)
            pyautogui.click()
            time.sleep(3)  # 等待登录完成
            
            self.log_step("✅ 已点击 Verify")
            return True
            
        except Exception as e:
            self.log_step(f"❌ 点击 Verify 失败: {e}")
            return False
    
    def launch_cursor(self) -> bool:
        """启动 Cursor 桌面应用"""
        try:
            import subprocess
            import os

            # 查找 Cursor 安装路径
            localappdata = os.environ.get("LOCALAPPDATA", "")
            programfiles = os.environ.get("ProgramFiles", "C:\\Program Files")
            programfiles_x86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")

            possible_paths = [
                os.path.join(localappdata, "Programs", "Cursor", "Cursor.exe"),
                os.path.join(programfiles, "Cursor", "Cursor.exe"),
                os.path.join(programfiles_x86, "Cursor", "Cursor.exe"),
            ]

            cursor_exe = None
            for path in possible_paths:
                if os.path.exists(path):
                    cursor_exe = path
                    break

            if not cursor_exe:
                self.log_step("⚠️ 未找到 Cursor 可执行文件")
                return False

            self.log_step(f"启动 Cursor: {cursor_exe}")
            subprocess.Popen([cursor_exe], creationflags=0x08000000)  # CREATE_NO_WINDOW
            self.log_step("等待 Cursor 启动（最多 15 秒）...")
            for i in range(15):
                time.sleep(1)
                # 检查是否已经有 Cursor 窗口
                hwnd = self.find_cursor_window()
                if hwnd:
                    self.log_step(f"Cursor 已启动（等待 {i+1} 秒）")
                    return True
            return True

        except Exception as e:
            self.log_step(f"❌ 启动 Cursor 失败: {e}")
            return False

    def run_auto_login(self) -> dict:
        """执行完整的自动登录流程"""
        self.log_step("=" * 60)
        self.log_step("开始 Cursor 桌面应用自动登录")
        self.log_step("=" * 60)

        try:
            # 1. 尝试查找 Cursor 窗口
            self.log_step("查找 Cursor 登录窗口...")
            hwnd = self.find_cursor_window()

            if not hwnd:
                self.log_step("未找到 Cursor 窗口，尝试启动 Cursor...")
                if not self.launch_cursor():
                    return {"success": False, "error": "无法启动 Cursor"}
                # 重新查找窗口
                self.log_step("重新查找 Cursor 窗口...")
                hwnd = self.find_cursor_window()
                if not hwnd:
                    return {"success": False, "error": "启动后仍无法找到 Cursor 窗口"}

            # 2. 点击 Log In
            if not self.click_log_in_button(hwnd):
                return {"success": False, "error": "无法点击 Log In"}
            
            time.sleep(2)
            
            # 4. 点击邮箱登录选项（如果有）
            self.click_sign_up_with_email(hwnd)
            time.sleep(1)
            
            # 5. 输入邮箱
            if not self.input_email(hwnd):
                return {"success": False, "error": "无法输入邮箱"}
            
            # 6. 点击 Continue
            if not self.click_continue(hwnd):
                return {"success": False, "error": "无法点击 Continue"}
            
            # 7. 等待验证码
            otp = self.wait_and_get_otp()
            if not otp:
                return {"success": False, "error": "无法获取验证码"}
            
            # 8. 输入验证码
            if not self.input_otp(hwnd, otp):
                return {"success": False, "error": "无法输入验证码"}
            
            # 9. 点击 Verify
            if not self.click_verify(hwnd):
                return {"success": False, "error": "无法点击 Verify"}
            
            self.log_step("=" * 60)
            self.log_step("✅ 自动登录流程完成！")
            self.log_step("=" * 60)
            
            return {
                "success": True,
                "email": self.email,
                "message": "自动登录成功"
            }
            
        except Exception as e:
            error_msg = f"自动登录失败: {e}"
            self.log_step(f"❌ {error_msg}")
            traceback.print_exc()
            return {"success": False, "error": error_msg}


# 便捷函数
def auto_login_cursor_desktop(email: str, otp_callback: Callable[[], str]) -> dict:
    """便捷函数：自动登录 Cursor 桌面应用"""
    automation = CursorDesktopAutomation(email=email, otp_callback=otp_callback)
    return automation.run_auto_login()


if __name__ == "__main__":
    # 测试
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument("--email", required=True)
    parser.add_argument("--mailbox", choices=["gptmail", "tempmail"], default="gptmail")
    args = parser.parse_args()
    
    # 创建验证码回调
    def get_otp():
        if args.mailbox == "gptmail":
            from core.base_mailbox import GptMailMailbox
            mailbox = GptMailMailbox()
            return mailbox.wait_for_code(timeout=60)
        return None
    
    result = auto_login_cursor_desktop(args.email, get_otp)
    print(json.dumps(result, indent=2, ensure_ascii=False))
