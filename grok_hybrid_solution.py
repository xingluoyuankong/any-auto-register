#!/usr/bin/env python3
"""
混合解决方案：浏览器获取会话 + 纯协议快速操作
基于Cloudflare绕过的最佳实践
"""
import os
import sys
import time
import json
import random
import struct
import secrets
import string
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from DrissionPage import Chromium, ChromiumOptions
    from DrissionPage.errors import PageDisconnectedError
    DRISSIONPAGE_AVAILABLE = True
except ImportError:
    DRISSIONPAGE_AVAILABLE = False

try:
    from curl_cffi import requests as cffi_requests
    from curl_cffi.requests import BrowserType
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

try:
    from core.base_mailbox import create_mailbox
    MAILBOX_AVAILABLE = True
except ImportError:
    MAILBOX_AVAILABLE = False


class HybridGrokSolution:
    """混合解决方案：浏览器 + 纯协议"""
    
    # 配置常量
    ACCOUNTS_URL = "https://accounts.x.ai"
    TURNSTILE_SITEKEY = "0x4AAAAAAAhr9JGVDZbrZOo0"
    NEXT_ACTION = "7f69646bb11542f4cad728680077c67a09624b94e0"
    
    def __init__(self, proxy: Optional[str] = None, log_fn=print):
        self.log = log_fn
        self.proxy = proxy
        self.browser = None
        self.page = None
        self.protocol_session = None
        self.session_cookies = {}
        self.temp_dir = None
        
        # 初始化组件
        self._init_browser()
        self._init_protocol()
    
    def _init_browser(self):
        """初始化浏览器组件"""
        if not DRISSIONPAGE_AVAILABLE:
            raise Exception("DrissionPage 不可用，无法初始化浏览器")
        
        self.log("🔄 初始化浏览器组件...")
        
    def _init_protocol(self):
        """初始化协议组件"""
        if not CURL_CFFI_AVAILABLE:
            raise Exception("curl_cffi 不可用，无法初始化协议")
        
        self.log("🔄 初始化协议组件...")
        
        # 创建高级协议session
        self.protocol_session = cffi_requests.Session(
            impersonate=BrowserType.chrome133a,
            timeout=30,
        )
        
        if self.proxy:
            self.protocol_session.proxies = {"http": self.proxy, "https": self.proxy}
        
        self.protocol_session.verify = False
    
    def start_browser_session(self) -> bool:
        """启动浏览器获取会话"""
        self.log("🔄 启动浏览器获取会话...")
        
        try:
            # 创建浏览器选项
            options = ChromiumOptions()
            options.set_argument("--no-sandbox")
            options.set_argument("--disable-gpu")
            options.set_argument("--disable-dev-shm-usage")
            options.set_timeouts(base=1)
            
            # 添加Turnstile扩展
            extension_path = self._get_turnstile_extension()
            if extension_path and Path(extension_path).exists():
                options.add_extension(extension_path)
            
            # 设置代理
            if self.proxy:
                options.set_proxy(self.proxy)
            
            # 创建临时目录
            self.temp_dir = tempfile.mkdtemp(prefix="grok_hybrid_")
            options.set_user_data_path(self.temp_dir)
            
            # 启动浏览器
            self.browser = Chromium(options)
            tabs = self.browser.get_tabs()
            self.page = tabs[-1] if tabs else self.browser.new_tab()
            
            # 访问注册页面获取会话
            self.log("🔄 访问注册页面...")
            self.page.get(f"{self.ACCOUNTS_URL}/sign-up")
            time.sleep(3)
            
            # 等待Cloudflare验证完成
            self._wait_for_cloudflare_bypass()
            
            # 获取cookies
            self.session_cookies = self._extract_browser_cookies()
            self.log(f"✅ 获取到 {len(self.session_cookies)} 个cookies")
            
            # 同步cookies到协议session
            self._sync_cookies_to_protocol()
            
            self.log("✅ 浏览器会话获取成功")
            return True
            
        except Exception as e:
            self.log(f"❌ 浏览器会话获取失败: {e}")
            return False
    
    def _get_turnstile_extension(self) -> Optional[str]:
        """获取Turnstile扩展路径"""
        # 尝试从grok-register-main复制
        grok_extension = Path("E:/API管理工具/grok-register-main/turnstilePatch")
        if grok_extension.exists():
            return str(grok_extension)
        
        # 创建本地扩展
        local_extension = Path(__file__).parent / "turnstilePatch"
        if not local_extension.exists():
            self._create_turnstile_extension(local_extension)
        
        return str(local_extension) if local_extension.exists() else None
    
    def _create_turnstile_extension(self, path: Path):
        """创建Turnstile扩展"""
        path.mkdir(parents=True, exist_ok=True)
        
        # manifest.json
        manifest = {
            "manifest_version": 3,
            "name": "Turnstile Patcher",
            "version": "2.1",
            "content_scripts": [
                {
                    "js": ["./script.js"],
                    "matches": ["<all_urls>"],
                    "run_at": "document_start",
                    "all_frames": True,
                    "world": "MAIN"
                }
            ]
        }
        
        with open(path / "manifest.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        
        # script.js
        script = """function getRandomInt(min, max) {
    return Math.floor(Math.random() * (max - min + 1)) + min;
}

let screenX = getRandomInt(800, 1200);
let screenY = getRandomInt(400, 600);

Object.defineProperty(MouseEvent.prototype, 'screenX', { value: screenX });
Object.defineProperty(MouseEvent.prototype, 'screenY', { value: screenY });
"""
        
        with open(path / "script.js", "w", encoding="utf-8") as f:
            f.write(script)
    
    def _wait_for_cloudflare_bypass(self):
        """等待Cloudflare验证完成"""
        self.log("⏳ 等待Cloudflare验证完成...")
        
        for i in range(30):  # 最多等待30秒
            try:
                # 检查是否还在Cloudflare页面
                page_content = self.page.html
                if "cloudflare" not in page_content.lower():
                    self.log("✅ Cloudflare验证完成")
                    return True
                
                # 检查是否有邮箱输入框
                if self.page.ele('tag:input@@type=email', timeout=1):
                    self.log("✅ 找到邮箱输入框，验证完成")
                    return True
                
                time.sleep(1)
                
            except Exception:
                pass
        
        self.log("⚠️ Cloudflare验证超时，但继续尝试")
        return False
    
    def _extract_browser_cookies(self) -> Dict[str, str]:
        """提取浏览器cookies"""
        try:
            if hasattr(self.page, 'cookies'):
                # DrissionPage
                cookies = self.page.cookies()
                return {cookie['name']: cookie['value'] for cookie in cookies}
            else:
                # Selenium
                cookies = self.page.get_cookies()
                return {cookie['name']: cookie['value'] for cookie in cookies}
        except Exception as e:
            self.log(f"  ⚠️ Cookie提取异常: {e}")
            return {}
    
    def _sync_cookies_to_protocol(self):
        """同步cookies到协议session"""
        try:
            # 设置cookies到curl_cffi session
            for name, value in self.session_cookies.items():
                self.protocol_session.cookies.set(name, value)
            
            self.log(f"✅ 已同步 {len(self.session_cookies)} 个cookies到协议session")
            
        except Exception as e:
            self.log(f"  ⚠️ Cookie同步异常: {e}")
    
    def _pb_string(self, field: int, value: str) -> bytes:
        """protobuf字符串编码"""
        encoded = value.encode('utf-8')
        tag = (field << 3) | 2
        return self._varint(tag) + self._varint(len(encoded)) + encoded
    
    def _varint(self, n: int) -> bytes:
        """变长整数编码"""
        buf = []
        while True:
            b = n & 0x7F
            n >>= 7
            if n:
                buf.append(b | 0x80)
            else:
                buf.append(b)
                break
        return bytes(buf)
    
    def _grpc_frame(self, body: bytes) -> bytes:
        """gRPC帧格式"""
        return b'\x00' + struct.pack('>I', len(body)) + body
    
    def step1_send_otp_protocol(self, email: str) -> bool:
        """使用协议发送OTP"""
        self.log(f"📧 Step1: 协议发送OTP到 {email}...")
        
        try:
            # 设置协议headers
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
            }
            
            # 构建gRPC请求
            body = self._pb_string(1, email)
            response = self.protocol_session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/CreateEmailValidationCode',
                headers=headers,
                data=self._grpc_frame(body),
                timeout=15
            )
            
            self.log(f"  协议响应状态: {response.status_code}")
            
            # 检查响应
            if b'grpc-status:0' in response.content:
                self.log("  ✅ 验证码已发送")
                return True
            else:
                self.log(f"  ❌ 发送失败: {response.content}")
                return False
                
        except Exception as e:
            self.log(f"  ❌ 发送异常: {e}")
            return False
    
    def step2_verify_otp_protocol(self, email: str, code: str) -> bool:
        """使用协议验证OTP"""
        self.log(f"🔍 Step2: 协议验证OTP {code}...")
        
        try:
            headers = {
                'content-type': 'application/grpc-web+proto',
                'x-grpc-web': '1',
                'x-user-agent': 'grpc-web-javascript/0.1.0',
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
            }
            
            body = self._pb_string(1, email) + self._pb_string(2, code)
            response = self.protocol_session.post(
                f'{self.ACCOUNTS_URL}/auth_mgmt.AuthManagement/VerifyEmailValidationCode',
                headers=headers,
                data=self._grpc_frame(body),
                timeout=15
            )
            
            ok = b'grpc-status:0' in response.content
            self.log(f"  校验结果: {'✅ OK' if ok else '❌ FAIL'}")
            return ok
            
        except Exception as e:
            self.log(f"  ❌ 校验异常: {e}")
            return False
    
    def step3_signup_protocol(self, email: str, password: str, code: str,
                             given_name: str, family_name: str) -> str:
        """使用协议提交注册"""
        self.log("🔄 Step3: 协议注册提交...")
        
        try:
            # 获取Turnstile token
            turnstile = self._get_turnstile_token()
            if not turnstile:
                self.log("  ❌ 无法获取Turnstile token")
                return ""
            
            # 构建payload
            payload = [{
                'emailValidationCode': code,
                'createUserAndSessionRequest': {
                    'email': email,
                    'givenName': given_name,
                    'familyName': family_name,
                    'clearTextPassword': password,
                    'tosAcceptedVersion': 1,
                },
                'turnstileToken': turnstile,
            }]
            
            headers = {
                'content-type': 'application/json',
                'next-action': self.NEXT_ACTION,
                'Origin': 'https://accounts.x.ai',
                'Referer': 'https://accounts.x.ai/sign-up',
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36',
            }
            
            response = self.protocol_session.post(
                f'{self.ACCOUNTS_URL}/sign-up',
                headers=headers,
                json=payload,
                timeout=20
            )
            
            self.log(f"  注册响应状态: {response.status_code}")
            self.log(f"  响应内容: {response.text[:200]}...")
            
            return response.text
            
        except Exception as e:
            self.log(f"  ❌ 注册异常: {e}")
            return ""
    
    def _get_turnstile_token(self) -> str:
        """获取Turnstile token"""
        try:
            # 尝试从浏览器获取
            if self.page:
                token = self.page.run_js("try { return turnstile.getResponse() } catch(e) { return null }")
                if token:
                    self.log(f"  ✅ 从浏览器获取Turnstile token: {token[:40]}...")
                    return token
            
            # 回退到验证码服务
            from core.base_captcha import YesCaptcha
            solver = YesCaptcha("")
            return solver.solve_turnstile('https://accounts.x.ai/sign-up', self.TURNSTILE_SITEKEY)
            
        except Exception as e:
            self.log(f"  ⚠️ Turnstile token获取失败: {e}")
            return ""
    
    def register_grok_hybrid(self, email: str = None) -> bool:
        """混合注册流程"""
        try:
            # 步骤1: 浏览器获取会话
            if not self.start_browser_session():
                return False
            
            # 创建邮箱
            if not email:
                if not MAILBOX_AVAILABLE:
                    self.log("❌ 邮箱服务不可用")
                    return False
                
                mailbox = create_mailbox("guerrillamail_api", {})
                email_account = mailbox.get_email()
                email = email_account.email
            
            # 步骤2: 协议发送OTP
            if not self.step1_send_otp_protocol(email):
                return False
            
            # 步骤3: 等待验证码
            self.log("⏳ 等待验证码...")
            # 这里应该实现真实的验证码获取逻辑
            test_code = "123456"  # 测试代码
            
            # 步骤4: 协议验证OTP
            verified = self.step2_verify_otp_protocol(email, test_code)
            if not verified:
                self.log("❌ OTP验证失败")
                return False
            
            # 步骤5: 协议提交注册
            password = "TestPassword123!"
            given_name = "Test"
            family_name = "User"
            
            result = self.step3_signup_protocol(email, password, test_code, given_name, family_name)
            if "success" in result.lower() or "session" in result.lower():
                self.log("✅ 混合注册成功!")
                return True
            else:
                self.log("❌ 注册提交失败")
                return False
                
        except Exception as e:
            self.log(f"❌ 混合注册异常: {e}")
            return False
        
        finally:
            self.cleanup()
    
    def cleanup(self):
        """清理资源"""
        if self.browser:
            try:
                self.browser.quit()
            except:
                pass
        
        if self.temp_dir and os.path.isdir(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir, ignore_errors=True)
            except:
                pass


def test_hybrid_solution():
    """测试混合解决方案"""
    print("🎯 测试混合解决方案")
    print("=" * 60)
    
    if not DRISSIONPAGE_AVAILABLE:
        print("❌ DrissionPage 不可用")
        return False
    
    if not CURL_CFFI_AVAILABLE:
        print("❌ curl_cffi 不可用")
        return False
    
    try:
        hybrid = HybridGrokSolution(log_fn=print)
        
        # 测试混合注册
        success = hybrid.register_grok_hybrid()
        
        if success:
            print("✅ 混合解决方案测试成功!")
        else:
            print("❌ 混合解决方案测试失败")
        
        return success
        
    except Exception as e:
        print(f"❌ 测试异常: {e}")
        import traceback
        print(f"详细错误: {traceback.format_exc()}")
        return False


if __name__ == "__main__":
    test_hybrid_solution()
