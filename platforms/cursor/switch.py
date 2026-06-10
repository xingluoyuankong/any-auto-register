"""
Cursor 账号切换 —— 写入本地配置文件，Cursor IDE 自动识别
支持 macOS / Windows / Linux
"""

import os
import json
import logging
import tempfile
import platform
import subprocess
import time
from typing import Tuple

from core.desktop_apps import build_desktop_app_state

logger = logging.getLogger(__name__)


def _cursor_headers(token: str) -> dict:
    return {
        "Cookie": f"WorkosCursorSessionToken={token}",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/145.0.0.0 Safari/537.36",
    }


def _get_cursor_config_dir() -> str:
    """获取 Cursor 配置目录路径"""
    system = platform.system()
    
    if system == "Darwin":  # macOS
        home = os.path.expanduser("~")
        return os.path.join(home, "Library", "Application Support", "Cursor", "User")
    
    elif system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        return os.path.join(appdata, "Cursor", "User")
    
    else:  # Linux
        home = os.path.expanduser("~")
        config_home = os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config"))
        return os.path.join(config_home, "Cursor", "User")


def _get_cursor_storage_path() -> str:
    """获取 Cursor storage.json 路径"""
    config_dir = _get_cursor_config_dir()
    return os.path.join(config_dir, "globalStorage", "storage.json")


def _cursor_install_paths() -> list[str]:
    system = platform.system()
    if system == "Darwin":
        home = os.path.expanduser("~")
        return [
            "/Applications/Cursor.app",
            os.path.join(home, "Applications", "Cursor.app"),
        ]
    if system == "Windows":
        localappdata = os.environ.get("LOCALAPPDATA", "")
        programfiles = os.environ.get("ProgramFiles", "C:\\Program Files")
        programfiles_x86 = os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)")
        return [
            os.path.join(localappdata, "Programs", "Cursor", "Cursor.exe"),  # 用户安装
            os.path.join(programfiles, "Cursor", "Cursor.exe"),  # 系统安装 64位
            os.path.join(programfiles_x86, "Cursor", "Cursor.exe"),  # 系统安装 32位
        ]
    return ["/usr/bin/cursor", os.path.expanduser("~/.local/bin/cursor")]


def _cursor_process_patterns() -> list[str]:
    system = platform.system()
    if system == "Darwin":
        return [
            "/Applications/Cursor.app/Contents/MacOS/Cursor",
            os.path.join(os.path.expanduser("~"), "Applications", "Cursor.app", "Contents", "MacOS", "Cursor"),
        ]
    if system == "Windows":
        return ["Cursor.exe"]
    return ["cursor"]


def _atomic_write(filepath: str, content: str):
    """原子写入：先写临时文件，再 rename"""
    dir_path = os.path.dirname(filepath)
    os.makedirs(dir_path, exist_ok=True)
    
    fd, tmp_path = tempfile.mkstemp(dir=dir_path, suffix=".tmp")
    try:
        os.write(fd, content.encode("utf-8"))
        os.close(fd)
        os.replace(tmp_path, filepath)
    except Exception:
        try:
            os.close(fd)
        except:
            pass
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def _kill_cursor_processes() -> bool:
    """强制结束所有 Cursor 进程"""
    try:
        import subprocess
        import time
        
        # 强制结束所有 Cursor 进程
        subprocess.run(
            ["taskkill", "/F", "/IM", "Cursor.exe"],
            capture_output=True,
            creationflags=0x08000000,
            timeout=10
        )
        
        # 等待进程完全退出
        for i in range(15):
            result = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq Cursor.exe"],
                capture_output=True,
                creationflags=0x08000000,
                timeout=3
            )
            if b"Cursor.exe" not in result.stdout:
                logger.info(f"Cursor 进程已完全退出（等待 {i+1} 秒）")
                return True
            time.sleep(1)
        
        logger.warning("Cursor 进程可能未完全退出")
        return False
        
    except Exception as e:
        logger.error(f"结束 Cursor 进程失败: {e}")
        return False


def switch_cursor_account(token: str, email: str = None, auto_restart: bool = True, ensure_closed: bool = True) -> Tuple[bool, str, dict]:
    """
    彻底切换 Cursor 账号 - 修改SQLite数据库和storage.json
    
    关键：Cursor使用SQLite数据库存储账号信息，不是storage.json
    
    Args:
        token: WorkosCursorSessionToken
        email: 目标邮箱（如果为None则尝试从token获取，建议直接传入）
        auto_restart: 是否自动重启 Cursor（默认 True）
        ensure_closed: 是否确保 Cursor 完全关闭后再写入（默认 True，这是关键）
    
    Returns:
        (success, message, details)
    """
    details = {"token_written": False, "restart_success": False, "cursor_was_running": False, "sqlite_updated": False}
    
    try:
        # 导入真正的破解工具（基于开源方案整合）
        from platforms.cursor.cursor_hack import hack_cursor_account
        
        # 获取邮箱信息：优先使用传入的email，否则尝试从API获取
        if not email:
            try:
                user_info = get_cursor_user_info(token)
                email = user_info.get("email") if user_info else None
            except:
                email = None
        
        # 如果还是没有email，从token中提取用户ID作为标识
        if not email:
            try:
                user_id = token.split("::")[0] if "::" in token else "unknown"
                email = f"{user_id}@cursor.local"
            except:
                email = "user@cursor.local"
        
        logger.info(f"[DEBUG] 开始真正的Cursor破解")
        logger.info(f"[DEBUG] 目标 token: {token[:50]}...")
        logger.info(f"[DEBUG] 目标邮箱: {email}")
        
        # 使用真正的破解方案（重置所有设备指纹+更新账号）
        success, message = hack_cursor_account(token, email)
        
        if success:
            details["token_written"] = True
            details["restart_success"] = True
            details["sqlite_updated"] = True
            details["device_id_reset"] = True
            details["fix_method"] = "cursor_hack_full"
            return True, f"✅ 账号切换成功！新账号: {email} (已重置设备指纹)", details
        else:
            details["hack_error"] = message
            return False, f"❌ 账号切换失败: {message}", details
        
    except Exception as e:
        logger.error(f"切换 Cursor 账号失败: {e}")
        details["error"] = str(e)
        return False, f"切换失败: {e}", details


def restart_cursor_ide() -> Tuple[bool, str]:
    """关闭并重启 Cursor IDE"""
    system = platform.system()
    
    try:
        if system == "Darwin":  # macOS
            # 关闭 Cursor
            subprocess.run(
                ["osascript", "-e", 'quit app "Cursor"'],
                capture_output=True,
                timeout=5
            )
            time.sleep(2.0)
            
            # 启动 Cursor
            cursor_app = "/Applications/Cursor.app"
            if os.path.exists(cursor_app):
                subprocess.Popen(["open", "-a", "Cursor"])
                return True, "Cursor IDE 已重启"
            return True, "已关闭 Cursor IDE（未找到应用路径，请手动启动）"
        
        elif system == "Windows":
            # 关闭 Cursor - 尝试多种方式
            logger.info("关闭 Cursor 进程...")
            
            # 先尝试优雅关闭（发送 WM_CLOSE）
            try:
                subprocess.run(
                    ["taskkill", "/IM", "Cursor.exe"],
                    capture_output=True,
                    creationflags=0x08000000,
                    timeout=3
                )
            except Exception:
                pass
            
            time.sleep(2)
            
            # 强制结束所有 Cursor 进程
            try:
                subprocess.run(
                    ["taskkill", "/IM", "Cursor.exe", "/F"],
                    capture_output=True,
                    creationflags=0x08000000,
                    timeout=5
                )
            except Exception:
                pass
            
            # 等待进程完全退出（最多10秒）
            for i in range(10):
                result = subprocess.run(
                    ["tasklist", "/FI", "IMAGENAME eq Cursor.exe"],
                    capture_output=True,
                    creationflags=0x08000000,
                    timeout=3
                )
                if b"Cursor.exe" not in result.stdout:
                    logger.info(f"Cursor 进程已退出（等待 {i+1} 秒）")
                    break
                time.sleep(1)
            else:
                logger.warning("Cursor 进程可能仍在运行")
            
            # 额外等待确保资源释放
            time.sleep(2)
            
            # 启动 Cursor - 使用所有可能的路径
            logger.info("启动 Cursor...")
            for cursor_exe in _cursor_install_paths():
                if os.path.exists(cursor_exe):
                    logger.info(f"找到 Cursor: {cursor_exe}")
                    # 使用 Popen 启动，不等待
                    subprocess.Popen(
                        [cursor_exe],
                        creationflags=0x08000000  # CREATE_NO_WINDOW
                    )
                    return True, "Cursor IDE 已重启"
            
            return False, "未找到 Cursor 可执行文件，请手动启动 Cursor"
        
        else:  # Linux
            # 关闭 Cursor
            subprocess.run(["pkill", "-f", "cursor"], capture_output=True, timeout=5)
            time.sleep(1.5)
            
            # 启动 Cursor
            for path in ["/usr/bin/cursor", os.path.expanduser("~/.local/bin/cursor")]:
                if os.path.exists(path):
                    subprocess.Popen([path])
                    return True, "Cursor IDE 已重启"
            
            try:
                subprocess.Popen(["cursor"])
                return True, "Cursor IDE 已重启"
            except FileNotFoundError:
                return True, "已关闭 Cursor IDE（未找到应用路径，请手动启动）"
    
    except Exception as e:
        logger.error(f"Cursor IDE 重启失败: {e}")
        return False, f"重启失败: {str(e)}"


def read_current_cursor_account() -> dict | None:
    """读取当前 Cursor IDE 正在使用的账号 token"""
    storage_path = _get_cursor_storage_path()
    
    if not os.path.exists(storage_path):
        return None
    
    try:
        with open(storage_path, "r", encoding="utf-8") as f:
            storage_data = json.load(f)
        
        token = storage_data.get("workos.sessionToken")
        if token:
            return {"token": token}
        return None
    
    except Exception as e:
        logger.error(f"读取 Cursor 配置失败: {e}")
        return None


def get_cursor_desktop_state() -> dict:
    current = read_current_cursor_account() or {}
    storage_path = _get_cursor_storage_path()
    config_dir = _get_cursor_config_dir()
    state = build_desktop_app_state(
        app_id="cursor",
        app_name="Cursor",
        process_patterns=_cursor_process_patterns(),
        install_paths=_cursor_install_paths(),
        binary_names=["cursor"],
        config_paths=[config_dir, storage_path],
        current_account_present=bool(current.get("token")),
        extra={
            "storage_path": storage_path,
        },
    )
    state["available"] = True
    return state


def get_cursor_user_info(token: str) -> dict | None:
    """通过 token 获取用户信息"""
    from curl_cffi import requests as curl_req
    
    try:
        r = curl_req.get(
            "https://cursor.com/api/auth/me",
            headers=_cursor_headers(token),
            impersonate="chrome124",
            timeout=15,
        )
        
        if r.status_code == 200:
            return r.json()
        return None
    
    except Exception as e:
        logger.error(f"获取 Cursor 用户信息失败: {e}")
        return None


def get_cursor_billing_info(token: str) -> dict | None:
    """获取 Cursor 套餐、试用与账单状态。"""
    from curl_cffi import requests as curl_req

    try:
        r = curl_req.get(
            "https://cursor.com/api/auth/stripe",
            headers={
                **_cursor_headers(token),
                "accept": "application/json",
                "content-type": "application/json",
            },
            impersonate="chrome124",
            timeout=15,
        )
        if r.status_code == 200:
            return r.json()
        logger.error("获取 Cursor 套餐状态失败: HTTP %s %s", r.status_code, r.text[:200])
        return None
    except Exception as e:
        logger.error(f"获取 Cursor 套餐状态失败: {e}")
        return None


def has_cursor_valid_payment_method(token: str) -> bool | None:
    """查询 Cursor 是否已绑定有效支付方式。"""
    from curl_cffi import requests as curl_req

    try:
        r = curl_req.get(
            "https://cursor.com/api/auth/has_valid_payment_method",
            headers={"accept": "application/json", **_cursor_headers(token)},
            impersonate="chrome124",
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json()
            return bool(data.get("hasValidPaymentMethod"))
        logger.error("获取 Cursor 支付方式状态失败: HTTP %s %s", r.status_code, r.text[:200])
        return None
    except Exception as e:
        logger.error(f"获取 Cursor 支付方式状态失败: {e}")
        return None


def get_cursor_usage(token: str, user_id: str) -> dict | None:
    """查询 Cursor usage 数据。"""
    from curl_cffi import requests as curl_req

    if not user_id:
        return None

    try:
        r = curl_req.get(
            f"https://cursor.com/api/usage?user={user_id}",
            headers={"accept": "application/json", **_cursor_headers(token)},
            impersonate="chrome124",
            timeout=15,
        )
        if r.status_code == 200:
            return r.json()
        logger.error("获取 Cursor usage 失败: HTTP %s %s", r.status_code, r.text[:200])
        return None
    except Exception as e:
        logger.error(f"获取 Cursor usage 失败: {e}")
        return None


def summarize_cursor_usage(usage_data: dict | None) -> dict | None:
    """提炼更适合 UI 展示的 Cursor usage 摘要。"""
    if not usage_data:
        return None

    summary = {
        "start_of_month": usage_data.get("startOfMonth"),
        "models": {},
        "has_any_limit": False,
    }
    for model_name, value in usage_data.items():
        if model_name == "startOfMonth" or not isinstance(value, dict):
            continue
        max_token_usage = value.get("maxTokenUsage")
        max_request_usage = value.get("maxRequestUsage")
        model_summary = {
            "num_requests": value.get("numRequests"),
            "num_requests_total": value.get("numRequestsTotal"),
            "num_tokens": value.get("numTokens"),
            "max_request_usage": max_request_usage,
            "max_token_usage": max_token_usage,
            "remaining_requests": None,
            "remaining_tokens": None,
        }
        if isinstance(max_request_usage, (int, float)) and isinstance(value.get("numRequests"), (int, float)):
            model_summary["remaining_requests"] = max_request_usage - value["numRequests"]
        if isinstance(max_token_usage, (int, float)) and isinstance(value.get("numTokens"), (int, float)):
            model_summary["remaining_tokens"] = max_token_usage - value["numTokens"]
        if max_token_usage is not None or max_request_usage is not None:
            summary["has_any_limit"] = True
        summary["models"][model_name] = model_summary
    return summary


def generate_cursor_checkout_link(
    token: str,
    *,
    tier: str = "pro",
    allow_trial: bool = True,
    allow_automatic_payment: bool = False,
    yearly: bool = False,
) -> str | None:
    """生成 Cursor Pro 结账链接，可用于 7 天试用入口。"""
    from curl_cffi import requests as curl_req

    try:
        r = curl_req.post(
            "https://cursor.com/api/checkout",
            headers={
                "accept": "application/json",
                "content-type": "application/json",
                "origin": "https://cursor.com",
                "referer": "https://cursor.com/dashboard",
                **_cursor_headers(token),
            },
            json={
                "tier": tier,
                "allowTrial": allow_trial,
                "allowAutomaticPayment": allow_automatic_payment,
                "yearly": yearly,
            },
            impersonate="chrome124",
            timeout=20,
        )
        if r.status_code == 200:
            try:
                payload = r.json()
            except Exception:
                payload = r.text
            if isinstance(payload, str) and payload.startswith("https://"):
                return payload
        logger.error("生成 Cursor 结账链接失败: HTTP %s %s", r.status_code, r.text[:300])
        return None
    except Exception as e:
        logger.error(f"生成 Cursor 结账链接失败: {e}")
        return None
