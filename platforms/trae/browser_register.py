"""Trae.ai 浏览器注册流程（Camoufox）。

注册流程：
  1. 打开 trae.ai/sign-up
  2. 填写邮箱 → 点击 "Send Code"
  3. 等待邮箱验证码（6位）→ 填写
  4. 填写密码 → 点击 "Sign Up"
  5. 等待跳转到 trae.ai 主页
  6. 从 Cookie / localStorage 提取 token

注意：Trae 使用 ByteDance Passport 系统，API 请求带有 X-Bogus/X-Gnarly 签名头，
浏览器模式自动生成这些头，无需额外处理。
"""
import random
import string
import time
import json
import uuid
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from typing import Any, Callable, Optional

import requests
from camoufox.sync_api import Camoufox
from core.email.domain_guard import remember_blocked_mailbox_domain
from core.db import save_account  # 导入保存账号函数，注册成功后立即保存

# Trae 本地授权相关常量
TRAE_AUTH_CLIENT_ID = "ono9krqynydwx5"  # authConfig.TRAE.stable
TRAE_AUTH_PATH = "/authorization"  # Trae 授权页面路径
TRAE_AUTH_CALLBACK_PATH = "/authorize"  # 本地回调路径


def _is_mailbox_domain_risk(text: str) -> bool:
    lower = str(text or "").lower()
    return (
        "mailbox domain" in lower
        or "stable mailbox domains" in lower
        or "change to other stable mailbox" in lower
    )

TRAE_URL = "https://www.trae.ai"
TRAE_PASSPORT_DOMAIN = "ug-normal.trae.ai"

# 本地授权 URL 模式的超时配置（秒）
AUTH_URL_PAGE_LOAD_TIMEOUT = 30      # 授权页加载超时
AUTH_URL_INTERACTION_TIMEOUT = 20    # 授权页交互（找到邮箱输入框）超时
AUTH_URL_CALLBACK_TIMEOUT = 60       # 注册/登录后等待回调超时


def _is_local_callback_url(url: str) -> bool:
    """只在真正跳到本地回调地址时返回 True，避免把 query 参数里的 auth_callback_url 误判为已跳转。"""
    try:
        parsed = urlparse(url or "")
        host = (parsed.hostname or "").lower()
        return host in {"127.0.0.1", "localhost"}
    except Exception:
        return False


class _AuthCallbackHandler(BaseHTTPRequestHandler):
    """处理 Trae 授权回调的 HTTP 服务器"""
    
    token_data = None  # 类变量，存储收到的 token 数据
    
    def do_GET(self):
        """处理 GET /authorize 回调"""
        parsed = urlparse(self.path)
        if parsed.path == TRAE_AUTH_CALLBACK_PATH:
            # 从回调 URL 中提取参数
            params = parse_qs(parsed.query)
            _AuthCallbackHandler.token_data = dict(params)
            # 返回一个简单的成功页面
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(b'<html><body><h2>Login Successful!</h2><p>You can close this tab now.</p></body></html>')
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        # 静默日志
        pass


def _start_auth_callback_server(port=0):
    """启动本地授权回调服务器，返回 (server, port)"""
    _AuthCallbackHandler.token_data = None
    server = HTTPServer(('127.0.0.1', port), _AuthCallbackHandler)
    actual_port = server.server_address[1]
    # 在后台线程中运行
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, actual_port


def _stop_auth_callback_server(server):
    """停止本地授权回调服务器"""
    try:
        server.shutdown()
    except Exception:
        pass


def _build_trae_auth_url(callback_port, email=None):
    """构造 Trae 本地授权 URL（模拟 Trae IDE 的登录流程）
    
    参考 Trae IDE 的 OAuthenticator.z() 方法：
    ${loginHost}/authorization?login_version=1&auth_from=trae&login_channel=native_ide
    &plugin_version=...&auth_type=local&client_id=...&redirect=0
    &login_trace_id=...&auth_callback_url=http://127.0.0.1:PORT/authorize
    &machine_id=...&device_id=...&x_device_id=...&x_machine_id=...
    """
    callback_url = f"http://127.0.0.1:{callback_port}{TRAE_AUTH_CALLBACK_PATH}"
    machine_id = uuid.uuid4().hex[:32]
    device_id = uuid.uuid4().hex[:16]
    trace_id = uuid.uuid4().hex
    
    url = (
        f"{TRAE_URL}{TRAE_AUTH_PATH}"
        f"?login_version=1"
        f"&auth_from=trae"
        f"&login_channel=native_ide"
        f"&auth_type=local"
        f"&client_id={TRAE_AUTH_CLIENT_ID}"
        f"&redirect=0"
        f"&login_trace_id={trace_id}"
        f"&auth_callback_url={callback_url}"
        f"&machine_id={machine_id}"
        f"&device_id={device_id}"
    )
    
    if email:
        url += f"&email={email}"
    
    return url


def _build_proxy_config(proxy: Optional[str]) -> Optional[dict]:
    if not proxy:
        return None
    parsed = urlparse(proxy)
    if not parsed.scheme or not parsed.hostname or not parsed.port:
        return {"server": proxy}
    config = {"server": f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"}
    if parsed.username:
        config["username"] = parsed.username
    if parsed.password:
        config["password"] = parsed.password
    return config


def _proxy_requests_config(proxy: Optional[str]) -> Optional[dict]:
    if not proxy:
        return None
    parsed = urlparse(proxy)
    if parsed.scheme and parsed.hostname and parsed.port:
        url = proxy
    else:
        url = proxy if "://" in proxy else f"http://{proxy}"
    return {"http": url, "https": url}


def _preflight_trae_frontend(proxy: Optional[str], log_fn=print, timeout: int = 12) -> None:
    try:
        r = requests.get(
            f"{TRAE_URL}/sign-up",
            proxies=_proxy_requests_config(proxy),
            timeout=timeout,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if r.status_code >= 500:
            raise RuntimeError(f"HTTP {r.status_code}")
    except Exception as exc:
        message = f"Trae 前端预检失败，当前代理不可用或不稳定: {exc}"
        log_fn(f"⚠️ {message}")
        raise RuntimeError(message)


def _wait_for_url(page, substring: str, timeout: int = 60) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if substring in page.url:
            return True
        time.sleep(1)
    return False


def _click_element(page, *selectors, timeout: int = 10) -> bool:
    """按选择器列表尝试点击第一个可见元素。"""
    deadline = time.time() + timeout
    while time.time() < deadline:
        for sel in selectors:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    el.click()
                    return True
            except Exception:
                pass
        time.sleep(0.5)
    return False


def _get_registration_error(page) -> str:
    """Return visible Trae signup errors that mean the OTP/register step failed."""
    try:
        text = page.evaluate("() => document.body ? document.body.innerText : ''") or ""
    except Exception:
        return ""

    lower_text = text.lower()
    error_markers = [
        "verification code is expired or incorrect",
        "incorrect",
        "expired",
        "try again",
        "invalid code",
        "mailbox domain",
        "at risk",
        "change to other stable mailbox domains",
        "this account is at risk",
    ]
    if any(marker in lower_text for marker in error_markers):
        for line in text.splitlines():
            line_text = line.strip()
            if line_text and any(marker in line_text.lower() for marker in error_markers):
                return line_text[:240]
        return "Registration failed with a verification-code error"
    return ""


def _int_value(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _goto_signup_with_retry(page, log_fn=print, attempts: int = 3, timeout_ms: int = 45000) -> None:
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            page.goto(f"{TRAE_URL}/sign-up", wait_until="domcontentloaded", timeout=timeout_ms)
            time.sleep(2)
            return
        except Exception as exc:
            last_error = exc
            log_fn(f"⚠️ 打开 Trae 注册页失败，第 {attempt}/{attempts} 次: {exc}")
            try:
                page.wait_for_timeout(1500 * attempt)
            except Exception:
                time.sleep(1.5 * attempt)
    raise RuntimeError(f"打开 Trae 注册页失败: {last_error}")


def _find_visible(page, selectors, timeout: int = 10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        for sel in selectors:
            try:
                el = page.query_selector(sel)
                if el and el.is_visible():
                    return el
            except Exception:
                pass
        time.sleep(0.5)
    return None


def _fill_email_input(page, email: str, timeout: int = 20):
    email_selectors = [
        'input[placeholder="Email"]',
        'input[type="email"]',
        'input[name="email"]',
        'input[placeholder*="email" i]',
    ]
    # ★ 重试逻辑：页面可能正在重渲染导致元素 detached
    for attempt in range(3):
        email_el = _find_visible(page, email_selectors, timeout=timeout if attempt == 0 else 5)
        if not email_el:
            raise RuntimeError(f"未找到邮箱输入框: {page.url}")
        try:
            email_el.click()
            email_el.fill(email)
            time.sleep(0.5)
            return email_el
        except Exception as e:
            if "not attached" in str(e).lower() and attempt < 2:
                # 元素 detached，页面可能在重渲染，等待后重试
                time.sleep(2)
                continue
            raise


def _find_otp_input(page, timeout: int = 10):
    otp_selectors = [
        'input[placeholder="Verification code"]',
        'input[placeholder*="verification" i]',
        'input[placeholder*="code" i]',
        'input[name="code"]',
        'input[autocomplete="one-time-code"]',
        'input[inputmode="numeric"]',
    ]
    return _find_visible(page, otp_selectors, timeout=timeout)


def _click_send_code_once(page) -> bool:
    try:
        el = page.locator('text="Send Code"').last
        if el.is_visible():
            el.click()
            return True
    except Exception:
        pass

    try:
        return bool(page.evaluate("""
        () => {
            const all = document.querySelectorAll('*');
            for (const el of all) {
                if (el.children.length === 0 && el.textContent.trim() === 'Send Code') {
                    el.click();
                    return true;
                }
            }
            return false;
        }
        """))
    except Exception:
        return False


def _send_code_response_is_success(response) -> tuple[bool, str]:
    try:
        if "/passport/web/email/send_code/" not in response.url:
            return False, ""
        text = response.text()
        try:
            data = json.loads(text)
        except Exception:
            data = {}
        if getattr(response, "status", 0) == 200 and data.get("message") == "success":
            return True, ""
        return False, text[:500]
    except Exception as exc:
        return False, str(exc)


def _send_code_and_wait_for_otp(page, email: str, log_fn=print, attempts: int = 3, confirm_timeout: int = 8):
    for attempt in range(1, attempts + 1):
        _fill_email_input(page, email, timeout=20)
        log_fn(f"发送验证码... ({attempt}/{attempts})")
        send_ok = False
        send_error = ""
        clicked = False
        try:
            with page.expect_response(lambda r: "/passport/web/email/send_code/" in r.url, timeout=15000) as response_info:
                clicked = _click_send_code_once(page)
            send_ok, send_error = _send_code_response_is_success(response_info.value)
        except Exception as exc:
            send_error = str(exc)
            if not clicked:
                clicked = _click_send_code_once(page)

        if not clicked:
            log_fn("⚠️ 未能点击 Send Code，尝试 Tab+Enter")
            try:
                with page.expect_response(lambda r: "/passport/web/email/send_code/" in r.url, timeout=15000) as response_info:
                    page.keyboard.press("Tab")
                    time.sleep(0.3)
                    page.keyboard.press("Enter")
                send_ok, send_error = _send_code_response_is_success(response_info.value)
            except Exception as exc:
                send_error = str(exc)

        if not send_ok:
            log_fn(f"⚠️ Send Code 未确认成功: {send_error or '未捕获到 send_code 响应'}")
            error_text = _get_registration_error(page)
            if error_text:
                raise RuntimeError(f"Trae 发送验证码失败: {error_text}")
            time.sleep(1)
            continue

        otp_el = _find_otp_input(page, timeout=confirm_timeout)
        if otp_el:
            log_fn("已点击 Send Code，发码接口成功，验证码输入框已出现")
            return otp_el

        error_text = _get_registration_error(page)
        if error_text:
            raise RuntimeError(f"Trae 发送验证码失败: {error_text}")

        log_fn("⚠️ Send Code 后未出现验证码输入框，检查是否页面刷新/邮箱被清空，准备重试")
        try:
            page.wait_for_load_state("domcontentloaded", timeout=5000)
        except Exception:
            pass
        time.sleep(1)

    raise RuntimeError(f"未出现验证码输入框: {page.url}")


def _get_trae_cloudide_token(page, log_fn=print) -> tuple:
    """注册完成后，用浏览器 session 调用 Trae API 获取 Cloud-IDE JWT token。

    流程同 core.py：
      step4: POST /cloudide/api/v3/trae/Login    （建立 IDE session）
      step5: POST /cloudide/api/v3/common/GetUserToken  →  Result.Token = Cloud-IDE JWT
      step6: POST /cloudide/api/v3/trae/CheckLogin  →  Region / UserId 等
    """
    BASE_URL = "https://ug-normal.trae.ai"
    API_SG = "https://api-sg-central.trae.ai"

    token = ""
    user_id = ""
    region = ""

    # step4: Trae Login（建立 IDE session）— 带重试
    login_ok = False
    for login_attempt in range(1, 4):  # 最多重试 3 次
        try:
            log_fn(f"调用 Trae Login API... (尝试 {login_attempt}/3)")
            # 先打印当前 cookies 用于诊断
            try:
                cookies = page.context.cookies()
                cookie_str = ", ".join([f"{c['name']}={c['value'][:20]}..." if len(c.get('value','')) > 20 else f"{c['name']}={c['value']}" for c in cookies])
                log_fn(f"   [诊断] 当前 cookies ({len(cookies)}个): {cookie_str[:300]}")
            except Exception:
                pass
            log_fn(f"   [诊断] 当前页面 URL: {page.url[:150]}")
            login_result = page.evaluate(f"""
            async () => {{
                const r = await fetch("{BASE_URL}/cloudide/api/v3/trae/Login?type=email", {{
                    method: "POST",
                    headers: {{"content-type": "application/json"}},
                    credentials: "include",
                    body: JSON.stringify({{
                        "UtmSource": "", "UtmMedium": "", "UtmCampaign": "",
                        "UtmTerm": "", "UtmContent": "", "BDVID": "",
                        "LoginChannel": "ide_platform"
                    }})
                }});
                return {{status: r.status, body: await r.text()}};
            }}
            """)
            status = int((login_result or {}).get("status", 0))
            if status == 200:
                login_ok = True
                break
            else:
                log_fn(f"⚠️ Trae Login status={status} body={(login_result.get('body') or '')[:300]}")
        except Exception as e:
            log_fn(f"⚠️ Trae Login 失败: {e}")
        if login_attempt < 3:
            time.sleep(3 * login_attempt)  # 递增等待

    # step5: GetUserToken → Cloud-IDE JWT
    try:
        log_fn("获取 Cloud-IDE JWT token...")
        result = page.evaluate(f"""
        async () => {{
            const r = await fetch("{API_SG}/cloudide/api/v3/common/GetUserToken", {{
                method: "POST",
                headers: {{"content-type": "application/json"}},
                credentials: "include",
                body: JSON.stringify({{}})
            }});
            return await r.json();
        }}
        """)
        token = (result or {}).get("Result", {}).get("Token", "") or ""
        if token:
            log_fn(f"✅ 获取到 Cloud-IDE JWT (长度={len(token)})")
    except Exception as e:
        log_fn(f"⚠️ GetUserToken 失败: {e}")

    # step6: CheckLogin → userId / Region
    if token:
        try:
            result2 = page.evaluate(f"""
            async () => {{
                const r = await fetch("{BASE_URL}/cloudide/api/v3/trae/CheckLogin", {{
                    method: "POST",
                    headers: {{
                        "content-type": "application/json",
                        "Authorization": "Cloud-IDE-JWT {token}"
                    }},
                    credentials: "include",
                    body: JSON.stringify({{"GetAIPayHost": true, "GetNickNameEditStatus": true}})
                }});
                return await r.json();
            }}
            """)
            res = (result2 or {}).get("Result", {})
            user_id = str(res.get("UserId", "") or res.get("userId", ""))
            region = res.get("Region", "")
        except Exception as e:
            log_fn(f"⚠️ CheckLogin 失败: {e}")

    # 兜底：从 Cookie 提取 user_id
    if not user_id:
        try:
            cookies = {c["name"]: c["value"] for c in page.context.cookies()}
            user_id = cookies.get("user_id", cookies.get("userId", ""))
        except Exception:
            pass

    # 终极兜底：从 JWT payload 解出 id
    if not user_id and token:
        try:
            import base64, json as _json
            payload = token.split(".")[1]
            payload += "==" * (4 - len(payload) % 4)
            data = _json.loads(base64.urlsafe_b64decode(payload))
            user_id = str(data.get("data", {}).get("id", ""))
        except Exception:
            pass

    return token, user_id, region


def relogin_and_get_token(
    email: str,
    password: str,
    *,
    proxy: Optional[str] = None,
    headless: bool = True,
    log_fn: Callable[[str], None] = print,
    extra: Optional[dict] = None,
) -> dict:
    """重新登录已有账号获取 Cloud-IDE JWT token。

    用于已注册成功但未获取到 token 的账号，通过浏览器重新登录来获取。
    支持两种模式：
    - auth URL 模式（默认）：通过本地 OAuth 回调获取 token
    - 传统模式：直接 sign-in + Cookie/API 提取 token

    Args:
        email: 已注册的邮箱
        password: 已注册的密码
        proxy: 代理地址
        headless: 是否无头模式
        log_fn: 日志函数
        extra: 额外参数（use_auth_url=True/False）

    Returns:
        包含 token, user_id, region 等信息的字典
    """
    extra = dict(extra or {})
    use_auth_url = extra.get("use_auth_url", True)  # 默认启用 auth URL
    auth_server = None
    auth_port = None
    callback_received = False
    
    if use_auth_url:
        try:
            auth_server, auth_port = _start_auth_callback_server()
            log_fn(f"✅ [relogin] 本地授权回调服务器已启动 (端口={auth_port})")
        except Exception as e:
            log_fn(f"⚠️ [relogin] 启动回调服务器失败: {e}")
            use_auth_url = False

    proxy_config = _build_proxy_config(proxy)
    launch_opts = {"headless": headless}
    if proxy_config:
        launch_opts["proxy"] = proxy_config

    log_fn(f"重新登录 Trae 账号: {email}")

    try:
        with Camoufox(**launch_opts) as browser:
            page = browser.new_page()

            if use_auth_url and auth_port:
                # ===== auth URL 模式 =====
                auth_url = _build_trae_auth_url(auth_port)  # ★ 不传 email，防止页面自动预填/跳步
                log_fn(f"打开 Trae 授权页（带本地回调）")
                log_fn(f"   授权 URL: {auth_url[:120]}...")
                
                # 尝试加载授权页，超时则回退
                auth_page_loaded = False
                try:
                    _preflight_trae_frontend(proxy, log_fn)
                    page.goto(auth_url, timeout=AUTH_URL_PAGE_LOAD_TIMEOUT * 1000, wait_until="domcontentloaded")
                    log_fn(f"   授权页已加载: {page.url}")
                    auth_page_loaded = True
                except Exception as e:
                    log_fn(f"⚠️ [relogin] 打开授权页超时/失败: {e}")
                
                if auth_page_loaded:
                    # 检查是否有登录表单（email 输入框）
                    try:
                        email_check = _find_visible(page, [
                            'input[placeholder="Email"]',
                            'input[type="email"]',
                            'input[name="email"]',
                            'input[placeholder*="email" i]',
                        ], timeout=AUTH_URL_INTERACTION_TIMEOUT)
                        if email_check:
                            log_fn("   ✅ 授权页可交互")
                        else:
                            log_fn(f"⚠️ 授权页未找到邮箱输入框，回退到传统模式")
                            use_auth_url = False
                    except Exception as e:
                        log_fn(f"⚠️ 检查授权页超时: {e}")
                        use_auth_url = False
                else:
                    use_auth_url = False
                
                # ★ 回退：导航到传统 sign-in
                if not use_auth_url:
                    if auth_server:
                        log_fn("关闭回调服务器（回退到传统模式）")
                        _stop_auth_callback_server(auth_server)
                        auth_server = None
                        auth_port = None
                    
                    log_fn("导航到传统登录页...")
                    try:
                        page.goto(f"{TRAE_URL}/sign-in", wait_until="domcontentloaded", timeout=30000)
                        time.sleep(3)
                    except Exception as e:
                        raise RuntimeError(f"打开登录页失败: {e}")
            else:
                # ===== 传统模式 =====
                log_fn("打开 Trae 登录页（传统模式）...")
                try:
                    _preflight_trae_frontend(proxy, log_fn)
                    page.goto(f"{TRAE_URL}/sign-in", wait_until="domcontentloaded", timeout=30000)
                    time.sleep(3)
                except Exception as e:
                    raise RuntimeError(f"打开登录页失败: {e}")

            # 填写邮箱
            log_fn(f"填写邮箱: {email}")
            email_selectors = [
                'input[placeholder="Email"]',
                'input[type="email"]',
                'input[name="email"]',
            ]
            email_el = _find_visible(page, email_selectors, timeout=20)
            if not email_el:
                raise RuntimeError("未找到邮箱输入框")
            email_el.click()
            email_el.fill(email)
            time.sleep(0.5)

            # 填写密码
            log_fn("填写密码...")
            pwd_selectors = [
                'input[placeholder="Password"]',
                'input[type="password"]',
                'input[name="password"]',
            ]
            pwd_el = _find_visible(page, pwd_selectors, timeout=10)
            if pwd_el:
                pwd_el.click()
                pwd_el.fill(password)
                time.sleep(0.5)

            # 点击 Sign In
            log_fn("点击 Sign In...")
            try:
                signin_btn = page.locator('text="Sign In"').last
                if signin_btn.is_visible():
                    signin_btn.click()
                    log_fn("已点击 Sign In")
            except Exception:
                page.evaluate("""
                () => {
                    const all = document.querySelectorAll('*');
                    for (const el of all) {
                        const t = el.textContent.trim();
                        if (el.children.length === 0 && (t === 'Sign In' || t === 'Sign in')) {
                            el.click();
                            return;
                        }
                    }
                }
                """)
                log_fn("已点击 Sign In (JS)")

            # 等待登录完成
            log_fn("等待登录完成...")
            
            if use_auth_url and auth_server:
                # ===== auth URL 模式：等待回调 =====
                deadline = time.time() + AUTH_URL_CALLBACK_TIMEOUT
                while time.time() < deadline:
                    if _AuthCallbackHandler.token_data is not None:
                        callback_received = True
                        log_fn("✅ [relogin] 本地授权回调已收到数据！")
                        break
                    
                    current_url = page.url
                    if "127.0.0.1" in current_url or "localhost" in current_url:
                        log_fn(f"   页面已重定向到本地回调: {current_url[:100]}")
                        time.sleep(2)
                        if _AuthCallbackHandler.token_data is not None:
                            callback_received = True
                            log_fn("✅ [relogin] 本地授权回调已收到数据！")
                        break
                    
                    if "sign-in" not in current_url and "trae.ai" in current_url:
                        try:
                            page.wait_for_load_state("networkidle", timeout=10000)
                        except Exception:
                            pass
                        log_fn(f"   页面已离开 sign-in，当前 URL: {current_url[:100]}")
                    
                    time.sleep(1)
                
                if not callback_received:
                    log_fn(f"⚠️ [relogin] 等待本地回调超时 ({AUTH_URL_CALLBACK_TIMEOUT}s)")
            else:
                # ===== 传统模式：等待页面跳转 =====
                deadline = time.time() + 60
                while time.time() < deadline:
                    if "sign-in" not in page.url and "trae.ai" in page.url:
                        try:
                            page.wait_for_load_state("networkidle", timeout=15000)
                        except Exception:
                            pass
                        break
                    time.sleep(2)

            # 额外等待确保页面稳定
            log_fn("等待页面稳定...")
            time.sleep(10)

            # ===== Token 提取 =====
            token = ""
            user_id = ""
            region = ""
            
            # 1. 检查本地回调数据
            if callback_received and _AuthCallbackHandler.token_data:
                callback_data = _AuthCallbackHandler.token_data
                log_fn(f"   回调数据: {list(callback_data.keys())}")
                if "code" in callback_data:
                    token = callback_data["code"][0] if isinstance(callback_data["code"], list) else callback_data["code"]
                if "token" in callback_data:
                    token = callback_data["token"][0] if isinstance(callback_data["token"], list) else callback_data["token"]
                if "user_id" in callback_data:
                    user_id = callback_data["user_id"][0] if isinstance(callback_data["user_id"], list) else callback_data["user_id"]
                if "region" in callback_data:
                    region = callback_data["region"][0] if isinstance(callback_data["region"], list) else callback_data["region"]
                
                if token:
                    log_fn(f"   ✅ 从本地回调获取到 token (长度={len(token)})")
            
            # 2. 传统方式提取
            if not token:
                # 传统模式下的 session 同步
                if not (use_auth_url and callback_received):
                    log_fn("同步 session 到 cloudide...")
                    try:
                        page.goto("https://www.trae.ai/", wait_until="domcontentloaded", timeout=30000)
                        time.sleep(5)
                        page.goto("https://www.trae.ai/dashboard", wait_until="domcontentloaded", timeout=30000)
                        time.sleep(5)
                    except Exception as e:
                        log_fn(f"⚠️ session 同步失败: {e}")
                
                log_fn("提取 Trae token...")
                token, user_id, region = _get_trae_cloudide_token(page, log_fn)

                # 重试逻辑
                for attempt, wait_sec in enumerate([15, 20], 1):
                    if token:
                        break
                    log_fn(f"⚠️ 第{attempt}次尝试未获取到 token，等待 {wait_sec}s 后重试...")
                    time.sleep(wait_sec)
                    token, user_id, region = _get_trae_cloudide_token(page, log_fn)

            if token:
                log_fn(f"✅ 获取到 token (长度={len(token)})")
            else:
                log_fn("❌ 未能获取到 token")

            return {
                "email": email,
                "password": password,
                "token": token,
                "user_id": user_id,
                "region": region,
                "cashier_url": "",
                "ai_pay_host": "",
            }

    finally:
        # ★ 确保关闭本地授权回调服务器
        if auth_server:
            log_fn("[relogin] 关闭本地授权回调服务器")
            _stop_auth_callback_server(auth_server)


class TraeBrowserRegister:
    def __init__(
        self,
        *,
        headless: bool = True,
        proxy: Optional[str] = None,
        otp_callback: Optional[Callable[[], str]] = None,
        log_fn: Callable[[str], None] = print,
        extra: Optional[dict] = None,
    ):
        self.headless = headless
        self.proxy = proxy
        self.otp_callback = otp_callback
        self.log = log_fn
        self.extra = dict(extra or {})

    def run(self, email: str, password: str) -> dict:
        if not self.otp_callback:
            raise RuntimeError("Trae 注册需要邮箱验证码但未提供 otp_callback")

        # 生成密码（如果未提供）
        if not password:
            password = (
                ''.join(random.choices(string.ascii_uppercase, k=2))
                + ''.join(random.choices(string.digits, k=3))
                + ''.join(random.choices(string.ascii_lowercase, k=5))
                + '!'
            )

        # 决定是否使用本地授权 URL 模式
        use_auth_url = self.extra.get("use_auth_url", True)  # 注册默认启用 auth URL
        auth_server = None
        auth_port = None
        callback_received = False
        account_saved = False
        
        if use_auth_url:
            try:
                auth_server, auth_port = _start_auth_callback_server()
                self.log(f"✅ 本地授权回调服务器已启动 (端口={auth_port})")
            except Exception as e:
                self.log(f"⚠️ 启动本地授权回调服务器失败: {e}")
                self.log("   将回退到直接 sign-up 模式")
                use_auth_url = False

        proxy = _build_proxy_config(self.proxy)
        launch_opts = {"headless": self.headless}
        if proxy:
            launch_opts["proxy"] = proxy

        try:
            with Camoufox(**launch_opts) as browser:
                page = browser.new_page()

                # ========== 第一步：打开页面（auth URL 模式 or 传统模式） ==========
                if use_auth_url and auth_port:
                    # ===== 本地授权 URL 模式 =====
                    auth_url = _build_trae_auth_url(auth_port)  # ★ 不传 email，防止页面自动预填/跳步导致 DOM detached
                    self.log(f"打开 Trae 授权页（带本地回调）")
                    self.log(f"   授权 URL: {auth_url[:120]}...")
                    _preflight_trae_frontend(self.proxy, self.log)
                    
                    # 尝试加载授权页，超时则回退到传统 sign-up URL
                    auth_page_loaded = False
                    try:
                        page.goto(auth_url, timeout=AUTH_URL_PAGE_LOAD_TIMEOUT * 1000, wait_until="domcontentloaded")
                        self.log(f"   授权页已加载: {page.url}")
                        auth_page_loaded = True
                    except Exception as e:
                        self.log(f"⚠️ 打开授权页超时/失败: {e}")
                    
                    if auth_page_loaded:
                        # 验证授权页是否可用（检查邮箱输入框是否存在）
                        self.log("   检查授权页是否可交互...")
                        try:
                            email_check_el = _find_visible(page, [
                                'input[placeholder="Email"]',
                                'input[type="email"]',
                                'input[name="email"]',
                                'input[placeholder*="email" i]',
                            ], timeout=AUTH_URL_INTERACTION_TIMEOUT)
                            if email_check_el:
                                self.log("   ✅ 授权页可交互，找到邮箱输入框")
                            else:
                                self.log(f"⚠️ 授权页已加载但未找到邮箱输入框 (URL={page.url[:100]})")
                                self.log("   回退到传统 sign-up 页面")
                                use_auth_url = False
                        except Exception as e:
                            self.log(f"⚠️ 检查授权页交互超时: {e}")
                            self.log("   回退到传统 sign-up 页面")
                            use_auth_url = False

                        # ★ 注册模式：auth URL 打开的是登录页，需要切换到注册表单
                        if use_auth_url:
                            page_text = ""
                            try:
                                page_text = page.inner_text("body")[:500].lower()
                            except Exception:
                                pass
                            self.log(f"   [诊断] 页面文本片段: {page_text[:200]}")
                            is_login_page = "log in" in page_text or "sign in" in page_text
                            is_signup_page = "sign up" in page_text or "sign-up" in page.url.lower()
                            self.log(f"   [诊断] is_login={is_login_page}, is_signup={is_signup_page}")
                            # ★ 强制切换：auth URL 注册模式一定是登录页，必须切到 Sign up
                            if True:  # 始终执行切换
                                self.log("   ⚡ 从登录页切换到 Sign up 注册表单...")
                                switched = False
                                
                                # 方法1：直接导航到 /sign-up（保留 redirect_url 参数）
                                try:
                                    current_url = page.url
                                    self.log(f"   当前URL: {current_url[:120]}")
                                    # 构造 sign-up URL：把 /login 改成 /sign-up，或追加参数
                                    signup_url = current_url.replace('/login?', '/sign-up?')
                                    if '/login' in current_url and '/sign-up' not in signup_url:
                                        if '?' not in signup_url:  # 没有 ? 说明 /login 后面没有参数
                                            signup_url = current_url.replace('/login', '/sign-up')
                                    # 也尝试纯 /sign-up
                                    alt_signup_url = 'https://www.trae.ai/sign-up'
                                    
                                    self.log(f"   尝试导航到注册页: {signup_url[:120]}...")
                                    page.goto(signup_url, timeout=15000, wait_until="domcontentloaded")
                                    time.sleep(3)
                                    
                                    # 验证是否真的切换了
                                    body_text = ""
                                    try:
                                        body_text = page.inner_text("body")[:300].lower()
                                    except Exception:
                                        pass
                                    
                                    has_signup = "sign up" in body_text or "create account" in body_text or "register" in body_text
                                    has_send_code = False
                                    try:
                                        send_btn = page.locator('button:has-text("Send Code"), button:has-text("Send code"), [type="submit"]')
                                        has_send_code = send_btn.count() > 0
                                    except Exception:
                                        pass
                                    
                                    self.log(f"   切换后URL: {page.url[:100]}")
                                    self.log(f"   [诊断] has_signup={has_signup}, has_send_code_btn={has_send_code}")
                                    
                                    if has_signup or has_send_code:
                                        switched = True
                                        self.log(f"   ✅ 已切换到注册表单")
                                    else:
                                        self.log(f"   ⚠️ 导航后仍像登录页，尝试备用方案...")
                                except Exception as e:
                                    self.log(f"   ⚠️ 导航到 sign-up 失败: {e}")
                                
                                # 方法2：如果导航失败，尝试点击 Sign up 链接 + 等待更久
                                if not switched:
                                    self.log("   尝试方法2：点击 Sign up 链接...")
                                    for sel in [
                                        'a:has-text("Sign up")',
                                        'text=Sign up',
                                        '*:has-text("Don\'t have an account") >> text="Sign up"',
                                    ]:
                                        try:
                                            link = page.locator(sel).first
                                            if link.is_visible(timeout=3000):
                                                # 用 force click + 等待更久
                                                link.click(force=True)
                                                self.log(f"   ✅ force clicked: {sel}")
                                                time.sleep(5)  # 等久一点
                                                # 检查页面是否变了
                                                btn = page.locator('button:has-text("Send Code"), button:has-text("Send code")')
                                                if btn.count() > 0 or "password" not in page.inner_text("body")[:500].lower():
                                                    switched = True
                                                    self.log(f"   ✅ 点击后切换成功")
                                                    break
                                        except Exception:
                                            continue
                                
                                # 方法3：JS 直接操作路由
                                if not switched:
                                    self.log("   尝试方法3：JS 路由切换...")
                                    try:
                                        result = page.evaluate("""() => {
                                            // 找 Sign up 链接并模拟完整点击（含 mousedown/mouseup/click）
                                            const all = document.querySelectorAll('a, span, div, button');
                                            for (const el of all) {
                                                const t = el.textContent.trim().toLowerCase();
                                                if (t === 'sign up' || t.endsWith(' sign up')) {
                                                    el.dispatchEvent(new MouseEvent('mousedown', {bubbles:true}));
                                                    el.dispatchEvent(new MouseEvent('mouseup', {bubbles:true}));
                                                    el.dispatchEvent(new MouseEvent('click', {bubbles:true}));
                                                    return el.tagName + ': ' + el.textContent.trim();
                                                }
                                            }
                                            return 'not found';
                                        }""")
                                        self.log(f"   JS 结果: {result}")
                                        time.sleep(5)
                                        switched = True  # 假设成功，继续流程
                                    except Exception as e:
                                        self.log(f"   JS 切换也失败: {e}")
                                
                                if not switched:
                                    self.log("   ❌ 所有切换方式都失败，继续在当前页面（可能失败）")
                    else:
                        self.log("   回退到传统 sign-up 页面")
                        use_auth_url = False
                    
                    # ★ 回退逻辑：如果 auth URL 模式失败，导航到传统 sign-up URL
                    if not use_auth_url:
                        if auth_server:
                            self.log("关闭本地授权回调服务器（已回退到传统模式）")
                            _stop_auth_callback_server(auth_server)
                            auth_server = None
                            auth_port = None
                        
                        self.log("导航到传统 Trae 注册页...")
                        _goto_signup_with_retry(
                            page,
                            self.log,
                            attempts=max(_int_value(self.extra.get("browser_goto_retry_attempts"), 3), 1),
                            timeout_ms=max(_int_value(self.extra.get("browser_goto_timeout_ms"), 45000), 5000),
                        )
                else:
                    # ===== 传统直接 sign-up 模式 =====
                    self.log("打开 Trae 注册页（传统模式）")
                    _preflight_trae_frontend(self.proxy, self.log)
                    _goto_signup_with_retry(
                        page,
                        self.log,
                        attempts=max(_int_value(self.extra.get("browser_goto_retry_attempts"), 3), 1),
                        timeout_ms=max(_int_value(self.extra.get("browser_goto_timeout_ms"), 45000), 5000),
                    )

                # ★ 授权页交互验证通过后，额外等待让页面动态渲染稳定
                # （auth URL 页面可能有额外的 JS 初始化）
                if use_auth_url:
                    time.sleep(2)

                # 2. 填写邮箱
                self.log(f"填写邮箱: {email}")
                _fill_email_input(page, email)

                # 3. 点击 "Send Code" 按钮
                otp_el = _send_code_and_wait_for_otp(
                    page,
                    email,
                    self.log,
                    attempts=max(_int_value(self.extra.get("browser_send_code_retry_attempts"), 3), 1),
                    confirm_timeout=max(_int_value(self.extra.get("browser_send_code_confirm_timeout"), 8), 1),
                )

                # 4. 等待邮箱验证码
                self.log("等待邮箱验证码...")
                code = self.otp_callback()
                if not code:
                    raise RuntimeError("未获取到邮箱验证码")
                self.log(f"填写验证码: {code}")
                otp_el.click()
                otp_el.fill(str(code).strip())
                time.sleep(0.5)

                # 5. 填写密码
                self.log("填写密码...")
                pwd_selectors = [
                    'input[placeholder="Password"]',
                    'input[type="password"]',
                    'input[name="password"]',
                ]
                for sel in pwd_selectors:
                    try:
                        el = page.query_selector(sel)
                        if el and el.is_visible():
                            el.click()
                            el.fill(password)
                            time.sleep(0.3)
                            break
                    except Exception:
                        pass

                # 5.5 处理可能出现的 Turnstile
                try:
                    from run_headed.turnstile_handler import wait_and_click_turnstile
                    wait_and_click_turnstile(page, timeout=15, log_fn=self.log)
                except Exception:
                    pass

                # 6. 点击 "Sign Up"
                self.log("提交注册...")
                signup_clicked = False
                signup_submit_attempted = False
                submit_selectors = [
                    'button:has-text("Sign Up")',
                    'button:has-text("Sign up")',
                    'button[type="submit"]',
                    'text="Sign Up"',
                ]
                deadline_signup = time.time() + 20
                while time.time() < deadline_signup and not signup_clicked:
                    before_url = page.url
                    for sel in submit_selectors:
                        try:
                            el = page.locator(sel).last
                            if el.count() > 0 and el.is_visible(timeout=3000):
                                signup_submit_attempted = True
                                try:
                                    el.dispatch_event('mousedown')
                                    time.sleep(0.1)
                                    el.dispatch_event('mouseup')
                                    time.sleep(0.1)
                                    el.dispatch_event('click')
                                except Exception:
                                    pass
                                try:
                                    el.click(force=True, timeout=5000)
                                except Exception:
                                    pass
                                self.log(f"已尝试提交 Sign Up: {sel}")
                                time.sleep(2)
                                after_url = page.url
                                if after_url != before_url or "sign-up" not in after_url:
                                    signup_clicked = True
                                    self.log(f"✅ Sign Up 提交后页面状态变化: {after_url[:100]}")
                                    break
                        except Exception as e:
                            self.log(f"Sign Up 点击失败 {sel}: {e}")
                            continue
                    if signup_clicked:
                        break
                    try:
                        js_result = page.evaluate("""
                        () => {
                            function submitLike(el) {
                                ['mousedown','mouseup','click'].forEach(type => {
                                    el.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, view: window }));
                                });
                                el.click();
                            }
                            const all = document.querySelectorAll('button, div[role="button"], span, a');
                            for (const el of all) {
                                const t = (el.textContent || '').trim().toLowerCase();
                                if (t === 'sign up' || t === 'sign up now') {
                                    submitLike(el);
                                    return 'exact:' + t;
                                }
                            }
                            for (const el of all) {
                                const t = (el.textContent || '').trim().toLowerCase();
                                if (t === 'sign up' || t === 'sign up now' || t.includes('sign up')) {
                                    submitLike(el);
                                    return 'partial:' + t;
                                }
                            }
                            const form = document.querySelector('form');
                            if (form) {
                                if (typeof form.requestSubmit === 'function') {
                                    form.requestSubmit();
                                    return 'form.requestSubmit';
                                }
                                form.submit();
                                return 'form.submit';
                            }
                            return 'not found';
                        }
                        """)
                        signup_submit_attempted = signup_submit_attempted or js_result != 'not found'
                        self.log(f"Sign Up JS 提交结果: {js_result}")
                        time.sleep(2)
                        after_url = page.url
                        if after_url != before_url or "sign-up" not in after_url:
                            signup_clicked = True
                            self.log(f"✅ JS 提交后页面状态变化: {after_url[:100]}")
                            break
                    except Exception as e:
                        self.log(f"Sign Up JS 提交失败: {e}")
                    if not signup_clicked:
                        try:
                            signup_submit_attempted = True
                            page.keyboard.press("Enter")
                            self.log("已尝试 Enter 提交 Sign Up")
                            time.sleep(2)
                            after_url = page.url
                            if after_url != before_url or "sign-up" not in after_url:
                                signup_clicked = True
                                self.log(f"✅ Enter 提交后页面状态变化: {after_url[:100]}")
                                break
                        except Exception as e:
                            self.log(f"Enter 提交失败: {e}")
                    time.sleep(1)

                if not signup_clicked and signup_submit_attempted:
                    self.log("⚠️ Sign Up 已尝试提交，但页面仍无变化")

                time.sleep(3)

                # 7. 等待注册完成
                self.log("等待注册完成...")
                
                if use_auth_url and auth_server:
                    # ===== auth URL 模式：等待回调或进入 authorization 页面 =====
                    deadline_done = time.time() + AUTH_URL_CALLBACK_TIMEOUT
                    auth_transition_detected = False
                    while time.time() < deadline_done:
                        if _AuthCallbackHandler.token_data is not None:
                            callback_received = True
                            self.log("✅ 本地授权回调已收到数据！")
                            break
                        
                        current_url = page.url
                        if _is_local_callback_url(current_url):
                            self.log(f"   页面已重定向到本地回调: {current_url[:100]}")
                            time.sleep(2)
                            if _AuthCallbackHandler.token_data is not None:
                                callback_received = True
                                self.log("✅ 本地授权回调已收到数据！")
                            break
                        
                        if "/authorization" in current_url and "trae.ai" in current_url:
                            auth_transition_detected = True
                            self.log(f"   ✅ 注册后已进入 authorization 页面: {current_url[:100]}")
                            if not account_saved:
                                try:
                                    from core.base_platform import Account
                                    early_account = Account(
                                        platform="trae",
                                        email=email,
                                        password=password,
                                        token="",
                                        user_id="",
                                        extra={"registration_success": True, "token_acquired": False, "auth_url_mode": use_auth_url, "callback_received": callback_received, "entered_authorization": True},
                                    )
                                    saved = save_account(early_account)
                                    account_saved = True
                                    self.log(f"   ✅ 进入 authorization 后已立即保存账号到数据库 (id={saved.id})")
                                except Exception as e:
                                    self.log(f"   ⚠️ 进入 authorization 后立即保存账号失败(非致命): {e}")
                            try:
                                page.wait_for_load_state("networkidle", timeout=5000)
                            except Exception:
                                pass
                            break
                        
                        if "sign-up" not in current_url and "trae.ai" in current_url:
                            try:
                                page.wait_for_load_state("networkidle", timeout=5000)
                            except Exception:
                                pass
                            self.log(f"   页面已离开 sign-up，当前 URL: {current_url[:100]}")
                        
                        error_text = _get_registration_error(page)
                        if error_text:
                            if _is_mailbox_domain_risk(error_text):
                                remember_blocked_mailbox_domain(email, platform_name="trae", reason="Trae browser domain risk", log_fn=self.log)
                            raise RuntimeError(f"Trae 注册失败: {error_text}")
                        
                        time.sleep(1)
                    
                    if not callback_received and not auth_transition_detected:
                        self.log(f"⚠️ 等待本地回调超时 ({AUTH_URL_CALLBACK_TIMEOUT}s)")
                        self.log("   将使用传统 Cookie/API 方式提取 token")
                else:
                    # ===== 传统模式：只等待页面跳转 =====
                    deadline_done = time.time() + 30
                    while time.time() < deadline_done:
                        error_text = _get_registration_error(page)
                        if error_text:
                            if _is_mailbox_domain_risk(error_text):
                                remember_blocked_mailbox_domain(email, platform_name="trae", reason="Trae browser domain risk", log_fn=self.log)
                            raise RuntimeError(f"Trae 注册失败: {error_text}")
                        if "sign-up" not in page.url and "trae.ai" in page.url:
                            try:
                                page.wait_for_load_state("networkidle", timeout=10000)
                            except Exception:
                                pass
                            break
                        time.sleep(1)

                # 额外等待确保页面稳定
                time.sleep(15)
                current_url = page.url
                on_authorization_page = "/authorization" in current_url and "trae.ai" in current_url
                if not on_authorization_page:
                    error_text = _get_registration_error(page)
                    if error_text:
                        if _is_mailbox_domain_risk(error_text):
                            remember_blocked_mailbox_domain(email, platform_name="trae", reason="Trae browser domain risk", log_fn=self.log)
                        raise RuntimeError(f"Trae 注册失败: {error_text}")
                else:
                    self.log("   当前已在 authorization 页面，跳过注册页错误文案判定")
                if "sign-up" in current_url and not (use_auth_url and callback_received):
                    raise RuntimeError(f"Trae 注册未完成，仍停留在注册页: {current_url}")

                # ========== 注册成功！立即保存账号 ==========
                self.log(f"✓ 注册成功: {email}")
                if callback_received:
                    self.log(f"   ✅ 本地授权回调模式: 成功收到回调数据")
                self.log(f"   当前页面 URL: {page.url}")
                
                # ★★★ 立即保存账号到数据库！★★★
                if not account_saved:
                    try:
                        from core.base_platform import Account
                        early_account = Account(
                            platform="trae",
                            email=email,
                            password=password,
                            token="",
                            user_id="",
                            extra={"registration_success": True, "token_acquired": False, "auth_url_mode": use_auth_url, "callback_received": callback_received},
                        )
                        saved = save_account(early_account)
                        account_saved = True
                        self.log(f"   ✅ 账号已立即保存到数据库 (id={saved.id})")
                    except Exception as e:
                        self.log(f"   ⚠️ 立即保存账号失败(非致命): {e}")
                else:
                    self.log("   ✅ 账号此前已保存，跳过重复保存")
                
                # ===== Token 提取 =====
                # 优先级：1. 本地回调数据 → 2. 页面 Cookie/localStorage/API
                token = ""
                user_id = ""
                region = ""
                
                # 1. 检查本地回调数据
                if callback_received and _AuthCallbackHandler.token_data:
                    callback_data = _AuthCallbackHandler.token_data
                    self.log(f"   回调数据: {list(callback_data.keys())}")
                    if "code" in callback_data:
                        auth_code = callback_data["code"][0] if isinstance(callback_data["code"], list) else callback_data["code"]
                        self.log(f"   收到 authorization code: {auth_code[:20]}...")
                        token = auth_code
                    if "token" in callback_data:
                        token = callback_data["token"][0] if isinstance(callback_data["token"], list) else callback_data["token"]
                    if "user_id" in callback_data:
                        user_id = callback_data["user_id"][0] if isinstance(callback_data["user_id"], list) else callback_data["user_id"]
                    if "region" in callback_data:
                        region = callback_data["region"][0] if isinstance(callback_data["region"], list) else callback_data["region"]
                    
                    if token:
                        self.log(f"   ✅ 从本地回调获取到 token (长度={len(token)})")
                
                # 2. 如果回调没有 token，从页面提取
                if not token:
                    self.log("尝试从当前页面提取 Trae token...")
                    token, user_id, region = _get_trae_cloudide_token(page, self.log)
                
                # 3. ★ 注册后自动 relogin：用刚注册的账号密码触发 Trae IDE 登录回调
                if not token and email and password:
                    self.log("\n" + "="*60)
                    self.log("★ 注册成功但无 token，执行自动 relogin 触发本地 Trae 回调...")
                    self.log("="*60)
                    
                    # 重置回调服务器状态
                    _AuthCallbackHandler.token_data = None
                    
                    # 确保回调服务器还在运行
                    if not auth_server:
                        try:
                            auth_server, auth_port = _start_auth_callback_server()
                            self.log(f"   重新启动回调服务器 (端口={auth_port})")
                        except Exception as e:
                            self.log(f"   ⚠️ 重启回调服务器失败: {e}")
                    
                    if auth_server:
                        try:
                            current_login_url = page.url
                            if "/authorization" in current_login_url and "trae.ai" in current_login_url:
                                self.log(f"   复用当前 authorization 页面继续处理: {current_login_url[:120]}...")
                                try:
                                    page.wait_for_load_state("networkidle", timeout=5000)
                                except Exception:
                                    pass
                                time.sleep(2)
                            else:
                                login_auth_url = _build_trae_auth_url(auth_port)
                                self.log(f"   当前不在 authorization 页，重新打开登录授权页: {login_auth_url[:120]}...")
                                page.goto(login_auth_url, timeout=30000, wait_until="domcontentloaded")
                                time.sleep(5)
                                current_login_url = page.url
                            
                            post_registration_mode = True
                            
                            self.log(f"   登录/授权页已加载: {current_login_url[:100]})")
                            
                            # 检查页面类型 - 多种方法综合判断
                            body_text = ""
                            try:
                                body_text = page.inner_text("body")[:1000].lower()
                            except Exception as e:
                                self.log(f"   [诊断] inner_text 失败: {e}")
                            
                            # 方法1：文本内容判断
                            has_auth_text = (
                                "log in to trae desktop app" in body_text
                                or "log in and open trae" in body_text
                                or ("open trae" in body_text and "log in" in body_text)
                                or ("desktop app" in body_text and "log in" in body_text)
                            )
                            has_login_form_text = "log in" in body_text and ("email" in body_text or "password" in body_text or "continue with" in body_text or "forget password" in body_text)
                            has_signup_text = "don't have an account" in body_text or "sign up" in body_text
                            has_404_text = "404" in body_text or "page not found" in body_text or "not found" in body_text
                            on_authorization_url = "/authorization" in current_login_url and "trae.ai" in current_login_url
                            
                            # 方法2：检查是否存在授权按钮（放宽为 button/a/div[role=button]）
                            has_auth_button = False
                            try:
                                auth_btn = page.locator('button:has-text("Log in and open TRAE"), a:has-text("Log in and open TRAE"), div[role="button"]:has-text("Log in and open TRAE"), button:has-text("Open TRAE"), a:has-text("Open TRAE"), button:has-text("Log in"), a:has-text("Log in")')
                                has_auth_button = auth_btn.count() > 0 and auth_btn.first.is_visible(timeout=2000)
                            except Exception:
                                pass
                            
                            # 方法3：检查是否存在邮箱输入框
                            has_email_input = False
                            try:
                                email_inp = page.locator('input[type="email"], input[placeholder*="Email" i], input[name="email"]')
                                has_email_input = email_inp.count() > 0 and email_inp.first.is_visible(timeout=2000)
                            except Exception:
                                pass
                            
                            # 综合判断
                            is_auth_confirm_page = has_auth_text or has_auth_button or (post_registration_mode and on_authorization_url and not has_email_input and not has_404_text)
                            is_login_form_page = (has_login_form_text or has_email_input) and not is_auth_confirm_page
                            
                            self.log(f"   [诊断] body_text前200: {body_text[:200]}...")
                            self.log(f"   [诊断] has_auth_text={has_auth_text}, has_auth_button={has_auth_button}, has_email_input={has_email_input}, has_signup_text={has_signup_text}, has_404_text={has_404_text}, on_authorization_url={on_authorization_url}")
                            self.log(f"   [诊断] => 授权确认页={is_auth_confirm_page}, 登录表单页={is_login_form_page}, 注册痕迹={has_signup_text}")
                            if has_404_text:
                                self.log("   ⚠️ authorization 页面出现 404/Not Found 文本，说明当前 auth 页面数据可能失效或前端路由异常")
                            if post_registration_mode and has_signup_text and not is_auth_confirm_page and not has_email_input:
                                self.log("   ⚠️ 注册后阶段出现 sign-up 文本，禁止再走注册链路，只按登录/授权处理")
                            
                            if is_auth_confirm_page:
                                # ★ 授权确认页：先点击，然后等待进入登录表单页/本地回调
                                self.log("   [AUTH_DIAG_BUILD 20260514_1641] 检测到授权确认页，进入精确DOM定位模式...")
                                self.log("   检测到授权确认页，强制查找并点击登录确认按钮...")
                                confirm_clicked = False

                                def _after_confirm_click_changed() -> bool:
                                    try:
                                        after_url = page.url
                                        after_body = (page.inner_text("body") or "")[:1600].lower()
                                    except Exception:
                                        after_url = page.url
                                        after_body = ""
                                    login_form_appeared = (
                                        "forget password" in after_body
                                        or "continue with github" in after_body
                                        or "continue with google" in after_body
                                        or "password" in after_body
                                        or "email" in after_body
                                        or 'input[placeholder="email"]' in after_body
                                    )
                                    return after_url != current_login_url or _AuthCallbackHandler.token_data is not None or login_form_appeared

                                # 先枚举候选元素，记录文本，优先点击最像确认登录的那个
                                candidate_texts = []
                                try:
                                    candidates = page.evaluate("""() => {
                                        function visible(el) {
                                            const rect = el.getBoundingClientRect();
                                            const style = window.getComputedStyle(el);
                                            return rect.width > 2 && rect.height > 2 && style.display !== 'none' && style.visibility !== 'hidden';
                                        }
                                        const nodes = Array.from(document.querySelectorAll('*')).filter(el => {
                                            const txt = (el.innerText || el.textContent || el.value || '').trim();
                                            return txt && visible(el);
                                        });
                                        return nodes.slice(0, 1500).map((el, idx) => ({
                                            idx,
                                            tag: el.tagName,
                                            type: el.getAttribute('type') || '',
                                            role: el.getAttribute('role') || '',
                                            text: (el.innerText || el.textContent || el.value || '').trim(),
                                            cls: (el.className || '').toString(),
                                            aria: el.getAttribute('aria-label') || '',
                                        }));
                                    }""")
                                except Exception as e:
                                    candidates = []
                                    self.log(f"   ⚠️ 枚举授权页可见元素失败: {e}")

                                if candidates:
                                    for item in candidates[:80]:
                                        txt = (item.get('text') or item.get('aria') or '').strip()
                                        if txt:
                                            one_line = ' '.join(txt.split())
                                            candidate_texts.append(f"{item.get('tag')}[{item.get('idx')}]: {one_line[:80]}")
                                    if candidate_texts:
                                        self.log("   [授权页候选元素] " + " | ".join(candidate_texts[:20]))

                                try:
                                    clicked = page.evaluate("""() => {
                                        function visible(el) {
                                            const rect = el.getBoundingClientRect();
                                            const style = window.getComputedStyle(el);
                                            return rect.width > 2 && rect.height > 2 && style.display !== 'none' && style.visibility !== 'hidden';
                                        }
                                        function norm(s) {
                                            return (s || '').replace(/\s+/g, ' ').trim().toLowerCase();
                                        }
                                        function area(rect) {
                                            return Math.max(0, rect.width) * Math.max(0, rect.height);
                                        }
                                        function fire(el) {
                                            try { el.scrollIntoView({block:'center', inline:'center'}); } catch {}
                                            ['pointerdown','mousedown','pointerup','mouseup','click'].forEach(type => {
                                                try { el.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, view: window })); } catch {}
                                            });
                                            try { if (typeof el.click === 'function') el.click(); } catch {}
                                        }
                                        function describe(el) {
                                            if (!el) return null;
                                            const rect = el.getBoundingClientRect();
                                            const style = window.getComputedStyle(el);
                                            return {
                                                tag: el.tagName,
                                                text: norm(el.innerText || el.textContent || el.value || ''),
                                                cls: (el.className || '').toString(),
                                                role: el.getAttribute('role') || '',
                                                aria: el.getAttribute('aria-label') || '',
                                                pointerEvents: style.pointerEvents,
                                                cursor: style.cursor,
                                                zIndex: style.zIndex,
                                                onclick: typeof el.onclick === 'function',
                                                rect: {
                                                    left: Math.round(rect.left),
                                                    top: Math.round(rect.top),
                                                    width: Math.round(rect.width),
                                                    height: Math.round(rect.height),
                                                }
                                            };
                                        }
                                        const allVisible = Array.from(document.querySelectorAll('*')).filter(el => {
                                            const text = norm(el.innerText || el.textContent || el.value || '');
                                            if (!text || !visible(el)) return false;
                                            const tag = el.tagName;
                                            return tag !== 'HTML' && tag !== 'BODY';
                                        });
                                        const exactNodes = allVisible.map(el => {
                                            const rect = el.getBoundingClientRect();
                                            return { el, text: norm(el.innerText || el.textContent || el.value || ''), rect, area: area(rect) };
                                        }).filter(item => item.text === 'log in and open trae');
                                        const cancelNodes = allVisible.map(el => {
                                            const rect = el.getBoundingClientRect();
                                            return { el, text: norm(el.innerText || el.textContent || el.value || ''), rect, area: area(rect) };
                                        }).filter(item => item.text === 'cancel');
                                        const debugExact = exactNodes.slice(0, 10).map(item => {
                                            const cx = Math.floor(item.rect.left + item.rect.width / 2);
                                            const cy = Math.floor(item.rect.top + item.rect.height / 2);
                                            return { ...describe(item.el), center: { x: cx, y: cy }, hitChain: (document.elementsFromPoint(cx, cy) || []).slice(0, 6).map(describe) };
                                        });
                                        const debugCancel = cancelNodes.slice(0, 10).map(item => describe(item.el));
                                        let best = null;
                                        if (exactNodes.length > 0) {
                                            exactNodes.sort((a, b) => a.area - b.area || a.rect.top - b.rect.top || a.rect.left - b.rect.left);
                                            best = exactNodes[0];
                                        } else {
                                            const fallback = allVisible.map(el => {
                                                const text = norm(el.innerText || el.textContent || el.value || '');
                                                const rect = el.getBoundingClientRect();
                                                const a = area(rect);
                                                let score = 0;
                                                if (text.includes('log in and open trae')) score += 200;
                                                if (text.includes('open trae')) score += 120;
                                                if (text.includes('trae desktop app')) score += 80;
                                                if (text.includes('desktop app')) score += 30;
                                                if (text.includes('cancel')) score -= 80;
                                                if (text.includes('log in')) score += 50;
                                                return { el, text, rect, area: a, score };
                                            }).filter(item => item.score > 0 && item.area < 200000)
                                              .sort((a, b) => b.score - a.score || a.area - b.area || a.rect.top - b.rect.top || a.rect.left - b.rect.left);
                                            best = fallback[0] || null;
                                        }
                                        if (!best) {
                                            return { ok: false, reason: 'no-target-node', exactCount: exactNodes.length, cancelCount: cancelNodes.length, exact: debugExact, cancel: debugCancel };
                                        }
                                        const cx = Math.floor(best.rect.left + best.rect.width / 2);
                                        const cy = Math.floor(best.rect.top + best.rect.height / 2);
                                        const hitChain = (document.elementsFromPoint(cx, cy) || []).slice(0, 8).map(describe);
                                        let target = best.el;
                                        let depth = 0;
                                        const clickedChain = [];
                                        while (target && depth < 6) {
                                            clickedChain.push(describe(target));
                                            fire(target);
                                            target = target.parentElement;
                                            depth++;
                                        }
                                        const hit = document.elementFromPoint(cx, cy);
                                        if (hit) fire(hit);
                                        return {
                                            ok: true,
                                            chosen: describe(best.el),
                                            center: { x: cx, y: cy },
                                            exactCount: exactNodes.length,
                                            cancelCount: cancelNodes.length,
                                            exact: debugExact,
                                            cancel: debugCancel,
                                            hitChain,
                                            clickedChain,
                                        };
                                    }""")
                                    self.log(f"   授权按钮智能点击结果: {clicked}")
                                    time.sleep(3)
                                    if _after_confirm_click_changed():
                                        confirm_clicked = True
                                        self.log("   ✅ 智能点击后检测到页面/表单变化")
                                    else:
                                        self.log("   ⚠️ 智能点击后页面/表单仍无变化")
                                        if isinstance(clicked, dict):
                                            self.log(f"   [精确诊断] exactCount={clicked.get('exactCount')} cancelCount={clicked.get('cancelCount')} chosen={clicked.get('chosen')} hitChain={clicked.get('hitChain')} clickedChain={clicked.get('clickedChain')}")
                                        if isinstance(clicked, dict) and clicked.get('center'):
                                            try:
                                                cx = int(clicked['center']['x'])
                                                cy = int(clicked['center']['y'])
                                                page.mouse.move(cx, cy)
                                                time.sleep(0.2)
                                                page.mouse.down()
                                                time.sleep(0.1)
                                                page.mouse.up()
                                                time.sleep(0.1)
                                                page.mouse.click(cx, cy)
                                                self.log(f"   已尝试点击精确目标中心坐标 ({cx}, {cy})")
                                                time.sleep(3)
                                                if _after_confirm_click_changed():
                                                    confirm_clicked = True
                                                    self.log("   ✅ 精确目标中心坐标点击后检测到页面/表单变化")
                                            except Exception as e:
                                                self.log(f"   精确目标中心坐标点击失败: {e}")
                                except Exception as e:
                                    self.log(f"   智能点击授权按钮失败: {e}")

                                if not confirm_clicked:
                                    for sel in [
                                        'button:has-text("Log in and open TRAE")',
                                        'a:has-text("Log in and open TRAE")',
                                        'div[role="button"]:has-text("Log in and open TRAE")',
                                        'button:has-text("Open TRAE")',
                                        'a:has-text("Open TRAE")',
                                        'button:has-text("Log in")',
                                        'a:has-text("Log in")',
                                        'div[role="button"]:has-text("Log in")',
                                        'button[class*="primary"]',
                                        'a[class*="primary"]',
                                        'button',
                                        'a',
                                    ]:
                                        try:
                                            btn = page.locator(sel).first
                                            if btn.count() > 0 and btn.is_visible(timeout=3000):
                                                btn.scroll_into_view_if_needed(timeout=3000)
                                                btn.dispatch_event('mousedown')
                                                time.sleep(0.1)
                                                btn.dispatch_event('mouseup')
                                                time.sleep(0.1)
                                                btn.dispatch_event('click')
                                                time.sleep(0.1)
                                                btn.click(force=True, timeout=5000)
                                                self.log(f"   已尝试点击授权按钮: {sel}")
                                                time.sleep(3)
                                                if _after_confirm_click_changed():
                                                    confirm_clicked = True
                                                    self.log(f"   ✅ 选择器点击后检测到页面/表单变化: {sel}")
                                                    break
                                                self.log("   ⚠️ 该选择器点击后页面与表单都无变化")
                                        except Exception as e:
                                            self.log(f"   点击失败 {sel}: {e}")
                                            continue

                                if not confirm_clicked:
                                    self.log("   跳过固定屏幕坐标点击：该方式无法精确定位真实目标，避免继续引入噪声")

                                if not confirm_clicked and candidate_texts:
                                    self.log("   ❌ 仍未点成，授权页候选文本: " + " | ".join(candidate_texts[:20]))

                                if confirm_clicked:
                                    self.log("   授权按钮已触发，等待跳转到登录页或本地回调...")
                                    transition_deadline = time.time() + 60
                                    while time.time() < transition_deadline:
                                        if _AuthCallbackHandler.token_data is not None:
                                            break
                                        cur = page.url
                                        try:
                                            cur_body = (page.inner_text("body") or "")[:1000].lower()
                                        except Exception:
                                            cur_body = ""
                                        if _is_local_callback_url(cur):
                                            break
                                        if (
                                            "login" in cur
                                            or "input[placeholder=\"Email\"]" in cur_body
                                            or "forget password" in cur_body
                                            or "continue with github" in cur_body
                                        ):
                                            self.log(f"   ✅ 已进入登录页: {cur[:100]}")
                                            is_login_form_page = True
                                            break
                                        time.sleep(1)
                                else:
                                    self.log("   ❌ 未能触发授权按钮后的页面变化")
                            
                            if is_login_form_page:
                                # 传统登录表单页
                                self.log("   检测到登录表单页，填写账号密码...")
                                
                                # 填写邮箱
                                email_filled = False
                                for attempt in range(3):
                                    try:
                                        email_input = _find_visible(page, [
                                            'input[placeholder="Email"]',
                                            'input[type="email"]',
                                            'input[name="email"]',
                                        ], timeout=10)
                                        if email_input:
                                            email_input.fill(email)
                                            email_filled = True
                                            self.log(f"   ✅ 已填写邮箱")
                                            break
                                    except Exception as e:
                                        self.log(f"   邮箱输入框查找失败(尝试{attempt+1}): {e}")
                                        time.sleep(2)
                                
                                if email_filled:
                                    time.sleep(1)
                                    
                                    # 填写密码
                                    pwd_filled = False
                                    for attempt in range(3):
                                        try:
                                            pwd_input = _find_visible(page, [
                                                'input[placeholder="Password"]',
                                                'input[type="password"]',
                                                'input[name="password"]',
                                            ], timeout=10)
                                            if pwd_input:
                                                pwd_input.fill(password)
                                                pwd_filled = True
                                                self.log(f"   ✅ 已填写密码")
                                                break
                                        except Exception as e:
                                            self.log(f"   密码输入框查找失败(尝试{attempt+1}): {e}")
                                            time.sleep(2)
                                    
                                    if pwd_filled:
                                        time.sleep(1)
                                        
                                        # 点击 Log in
                                        login_clicked = False
                                        for sel in ['button:has-text("Log in")', 'button[type="submit"]', 'button:has-text("Login")']:
                                            try:
                                                btn = page.locator(sel).first
                                                if btn.is_visible(timeout=5000):
                                                    btn.click()
                                                    login_clicked = True
                                                    self.log(f"   ✅ 已点击: {sel}")
                                                    break
                                            except Exception:
                                                continue
                                        
                                        if not login_clicked:
                                            try:
                                                page.keyboard.press("Enter")
                                                login_clicked = True
                                                self.log("   ✅ 已按 Enter 提交")
                                            except Exception:
                                                pass
                                        
                                        if login_clicked:
                                            # 等待回调或跳转
                                            self.log("   等待登录回调...")
                                            relogin_deadline = time.time() + 60
                                            callback_got = False
                                            while time.time() < relogin_deadline:
                                                if _AuthCallbackHandler.token_data is not None:
                                                    callback_got = True
                                                    self.log("   ✅ Relogin 回调收到数据！")
                                                    break
                                                cur = page.url
                                                if _is_local_callback_url(cur):
                                                    self.log(f"   页面跳转到本地: {cur[:100]}")
                                                    time.sleep(3)
                                                    if _AuthCallbackHandler.token_data is not None:
                                                        callback_got = True
                                                        self.log("   ✅ Relogin 回调收到数据！")
                                                    break
                                                err = _get_registration_error(page)
                                                if err:
                                                    self.log(f"   ⚠️ 登录错误: {err}")
                                                    break
                                                time.sleep(1)
                                            
                                            if callback_got and _AuthCallbackHandler.token_data:
                                                cb = _AuthCallbackHandler.token_data
                                                self.log(f"   Relogin 回调数据: {list(cb.keys())}")
                                                if "token" in cb:
                                                    t = cb["token"]
                                                    token = t[0] if isinstance(t, list) else t
                                                if "code" in cb:
                                                    c = cb["code"]
                                                    token = c[0] if isinstance(c, list) else c
                                                if "user_id" in cb:
                                                    u = cb["user_id"]
                                                    user_id = u[0] if isinstance(u, list) else u
                                                if "region" in cb:
                                                    r = cb["region"]
                                                    region = r[0] if isinstance(r, list) else r
                                                if token:
                                                    self.log(f"   ✅✅✅ 从 Relogin 回调获取到 token! (长度={len(token)})")
                                            else:
                                                self.log("   ⚠️ Relogin 未收到回调数据")
                                                self.log("   尝试从登录后页面提取 token...")
                                                time.sleep(5)
                                                t2, u2, r2 = _get_trae_cloudide_token(page, self.log)
                                                if t2:
                                                    token, user_id, region = t2, u2, r2
                                                    self.log(f"   ✅ 从登录后页面获取到 token! (长度={len(token)})")
                                    else:
                                        self.log("   ⚠️ 密码未填写成功")
                                else:
                                    self.log("   ⚠️ 邮箱未填写成功")
                            else:
                                self.log(f"   ⚠️ 未知页面类型，无法处理。URL: {page.url[:100]}")
                                
                        except Exception as e:
                            self.log(f"   ⚠️ Relogin 流程异常: {e}")
                            
                        self.log("="*60 + "\n")
                
                # 更新数据库中的 token
                if token:
                    try:
                        from core.base_platform import Account
                        token_account = Account(
                            platform="trae",
                            email=email,
                            password=password,
                            token=token,
                            user_id=user_id or "",
                            extra={"registration_success": True, "token_acquired": True, "region": region},
                        )
                        save_account(token_account)
                        self.log(f"   ✅ Token 已更新到数据库 (token长度={len(token)})")
                    except Exception as e:
                        self.log(f"   ⚠️ 更新 token 失败: {e}")
                
                # 打印 cookies
                try:
                    all_cookies = page.context.cookies()
                    cookie_names = [c["name"] for c in all_cookies]
                    self.log(f"   当前 Cookies: {cookie_names}")
                except Exception as e:
                    self.log(f"   获取 Cookies 失败: {e}")
                
                # === 调试模式：无 token 时保持浏览器打开30分钟 ===
                if not token:
                    self.log("⚠️ 未获取到 token")
                    self.log("🔍 [调试模式] 浏览器将保持打开 30 分钟...")
                    self.log("   请手动检查 DevTools")
                    
                    if self.headless:
                        self.log("⚠️ 当前是 headless 模式，无法看到浏览器窗口！")
                    
                    for i in range(30):
                        time.sleep(60)
                        remaining = 30 - i - 1
                        if remaining > 0 and remaining % 5 == 0:
                            self.log(f"   ⏰ 剩余 {remaining} 分钟...")
                            token, user_id, region = _get_trae_cloudide_token(page, self.log)
                            if token:
                                self.log(f"   ✅ 成功获取 token (长度={len(token)})！")
                                try:
                                    from core.base_platform import Account
                                    save_account(Account(
                                        platform="trae", email=email, password=password,
                                        token=token, user_id=user_id or "",
                                        extra={"registration_success": True, "token_acquired": True, "region": region},
                                    ))
                                    self.log(f"   ✅ Token 已更新到数据库")
                                except Exception as e:
                                    self.log(f"   ⚠️ 更新 token 失败: {e}")
                                break
                    
                    self.log("   30分钟已到")
                
                # ========== 返回账号信息 ==========
                self.log(f"✓ 账号已保存: {email}" + (f" token={len(token)} chars" if token else " (无token)"))
                return {
                    "email": email,
                    "password": password,
                    "token": token,
                    "user_id": user_id,
                    "region": region,
                    "cashier_url": "",
                    "ai_pay_host": "",
                    "registration_success": True,
                    "token_acquired": bool(token),
                }

        finally:
            # ★ 确保关闭本地授权回调服务器
            if auth_server:
                self.log("关闭本地授权回调服务器")
                _stop_auth_callback_server(auth_server)
