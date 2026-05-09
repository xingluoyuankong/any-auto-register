#!/usr/bin/env python3
"""
优化的邮箱服务集成
基于grok-register-main的GPTMail技术
"""
import os
import sys
import time
import random
import json
import re
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from urllib3.util.retry import Retry
import urllib3
import requests
from requests.adapters import HTTPAdapter

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from curl_cffi import requests as curl_requests
    CURL_CFFI_AVAILABLE = True
except ImportError:
    CURL_CFFI_AVAILABLE = False

# 禁用SSL警告
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


class OptimizedEmailService:
    """优化的邮箱服务"""
    
    # Chrome配置文件 (来自 grok-register-main)
    CHROME_PROFILES = [
        {
            "major": 131, "impersonate": "chrome131",
            "build": 6778, "patch_range": (69, 205),
            "sec_ch_ua": '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
        },
        {
            "major": 133, "impersonate": "chrome133a",
            "build": 6943, "patch_range": (33, 153),
            "sec_ch_ua": '"Not(A:Brand";v="99", "Google Chrome";v="133", "Chromium";v="133"',
        },
        {
            "major": 136, "impersonate": "chrome136",
            "build": 7103, "patch_range": (48, 175),
            "sec_ch_ua": '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
        },
    ]
    
    def __init__(self, config_path: Optional[str] = None):
        self.config = self._load_config(config_path)
        self.session = None
        self.current_fp = None
        
        # GPTMail配置
        self.gptmail_api_base = self.config.get("gptmail_api_base", "https://mail.chatgpt.org.uk").rstrip("/")
        self.gptmail_api_key = self.config.get("gptmail_api_key", "")
        self.proxy = self.config.get("proxy", "")
        
    def _load_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """加载配置"""
        if config_path and Path(config_path).exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        
        # 尝试从grok-register-main加载配置
        grok_config_path = Path("E:/API管理工具/grok-register-main/config.json")
        if grok_config_path.exists():
            try:
                with open(grok_config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        
        return {}
    
    def get_random_chrome_profile(self) -> Tuple[str, str, str, str]:
        """获取随机Chrome配置"""
        profile = random.choice(self.CHROME_PROFILES)
        major = profile["major"]
        build = profile["build"]
        patch = random.randint(*profile["patch_range"])
        full_ver = f"{major}.0.{build}.{patch}"
        ua = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{full_ver} Safari/537.36"
        return profile["impersonate"], full_ver, ua, profile["sec_ch_ua"]
    
    def create_session(self, impersonate: Optional[str] = None) -> requests.Session:
        """创建带TLS指纹伪装的HTTP会话"""
        if CURL_CFFI_AVAILABLE:
            session = curl_requests.Session(impersonate=impersonate or "chrome110")
        else:
            session = requests.Session()
            retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
            adapter = HTTPAdapter(max_retries=retry)
            session.mount("https://", adapter)
            session.mount("http://", adapter)
        
        # 设置代理
        if self.proxy:
            p = self.proxy if "://" in self.proxy else f"http://{self.proxy}"
            session.proxies = {"http": p, "https": p}
        
        session.verify = False
        return session
    
    def _ensure_session(self) -> requests.Session:
        """确保会话存在"""
        if not self.session:
            impersonate, _, _, _ = self.get_random_chrome_profile()
            self.current_fp = impersonate
            self.session = self.create_session(impersonate=impersonate)
        return self.session
    
    def create_temp_email_gptmail(self) -> Tuple[Optional[str], Optional[str]]:
        """通过GPTMail API创建临时邮箱 (基于grok-register-main)"""
        print("📧 初始化 GPTMail 网页会话...")
        
        session = self._ensure_session()
        
        # 获取随机UA
        _, _, ua, sec_ch_ua = self.get_random_chrome_profile()
        
        # 设置模拟浏览器的核心Headers
        base_headers = {
            "User-Agent": ua,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8,en-GB;q=0.7,en-US;q=0.6",
            "sec-ch-ua": sec_ch_ua,
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-origin",
            "Origin": self.gptmail_api_base,
            "Referer": f"{self.gptmail_api_base}/",
        }
        
        # curl_requests特殊处理
        kwargs = {}
        if CURL_CFFI_AVAILABLE and isinstance(session, curl_requests.Session):
            kwargs["impersonate"] = "chrome110"
        
        try:
            # 第一步：访问首页，获取初始cookies
            session.get(f"{self.gptmail_api_base}/", timeout=15, verify=False, **kwargs)
            
            # 第二步：获取初始游客Token
            token_res = session.post(
                f"{self.gptmail_api_base}/api/inbox-token",
                json={},  # 传空对象获取通用Session Token
                headers=base_headers,
                timeout=15,
                verify=False,
                **kwargs
            )
            
            guest_token = None
            if token_res.status_code == 200:
                guest_token = token_res.json().get("auth", {}).get("token")
            
            if not guest_token:
                print("  ⚠️ 获取初始Token失败，尝试直接生成...")
                headers = base_headers.copy()
            else:
                headers = base_headers.copy()
                headers["X-Inbox-Token"] = guest_token
            
            # 第三步：调用generate-email获取邮箱和正式Token
            res = session.get(
                f"{self.gptmail_api_base}/api/generate-email",
                headers=headers,
                timeout=15,
                verify=False,
                **kwargs
            )
            
            if res.status_code in [200, 201]:
                data = res.json()
                if data.get("success"):
                    email = data.get("data", {}).get("email")
                    email_token = (data.get("auth") or {}).get("token")
                    if email and email_token:
                        print(f"  ✅ 邮箱创建成功: {email}")
                        return email, email_token
                print(f"  ❌ 接口数据错误: {data.get('error', 'Unknown error')}")
            else:
                print(f"  ❌ 生成邮箱失败: {res.status_code} {res.text[:150]}")
        
        except Exception as e:
            print(f"  ❌ GPTMail流程异常: {e}")
        
        return None, None
    
    def fetch_emails_gptmail(self, email: str, email_token: str) -> List[Dict[str, Any]]:
        """获取GPTMail收件箱邮件列表"""
        session = self._ensure_session()

        # 设置Headers
        if "User-Agent" not in session.headers:
            _, _, ua, sec_ch_ua = self.get_random_chrome_profile()
            session.headers.update({
                "User-Agent": ua,
                "Accept": "application/json, text/plain, */*",
                "sec-ch-ua": sec_ch_ua,
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-origin",
            })

        # 刷新session cookie
        if not session.cookies.get("gm_sid"):
            try:
                session.get(f"{self.gptmail_api_base}/", timeout=10, verify=False)
            except Exception as e:
                print(f"    [Debug] 刷新cookie失败: {e}")

        try:
            res = session.get(
                f"{self.gptmail_api_base}/api/emails",
                params={"email": email},
                headers={
                    "X-Inbox-Token": email_token,
                    "Referer": f"{self.gptmail_api_base}/zh/{email}",
                },
                timeout=30,
                verify=False
            )
            print(f"    [Debug] 邮件列表API状态: {res.status_code}")
            if res.status_code == 200:
                data = res.json()
                if data.get("success"):
                    emails = data.get("data", {}).get("emails", [])
                    print(f"    [Debug] 获取到 {len(emails)} 封邮件")
                    return emails
                else:
                    print(f"    [Debug] API返回失败: {data.get('error', 'Unknown')}")
            else:
                print(f"    [Debug] API错误响应: {res.text[:200]}")
        except Exception as e:
            print(f"    [Debug] 获取邮件列表异常: {e}")

        return []
    
    def fetch_email_body_gptmail(self, msg_id: str, email_token: str) -> str:
        """获取GPTMail邮件详情"""
        session = self._ensure_session()
        
        if "User-Agent" not in session.headers:
            _, _, ua, sec_ch_ua = self.get_random_chrome_profile()
            session.headers.update({"User-Agent": ua, "sec-ch-ua": sec_ch_ua})
        
        try:
            res = session.get(
                f"{self.gptmail_api_base}/api/email/{msg_id}",
                headers={
                    "X-Inbox-Token": email_token,
                    "Referer": f"{self.gptmail_api_base}/",
                },
                timeout=30,
                verify=False
            )
            if res.status_code == 200:
                data = res.json()
                if data.get("success"):
                    detail = data.get("data", {})
                    return detail.get("content") or detail.get("html_content") or ""
        except Exception:
            pass
        
        return ""
    
    def extract_verification_code(self, content: str) -> Optional[str]:
        """从邮件内容提取验证码 (基于grok-register-main)"""
        if not content:
            return None
        
        # 清理HTML
        clean_text = re.sub(r"<[^>]+>", " ", content)
        clean_text = re.sub(r"\s+", " ", clean_text)
        
        print(f"      [Debug] 提取内容预览: {clean_text[:120]}...")
        
        # 策略1：HTML专用样式 (OpenAI/ChatGPT)
        m = re.search(r"background-color:\s*#F3F3F3[^>]*>[\s\S]*?(\d{6})[\s\S]*?</p>", content)
        if m:
            print(f"      [Debug] 命中 OpenAI HTML 策略: {m.group(1)}")
            return m.group(1)
        
        # 策略2：xAI格式 (3-3 或 4-4，如 FI5-INK 或 ABCD-1234)
        m = re.search(r"(?:code|confirmation|验证码|validate|below)[:\s]+([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", clean_text, re.I)
        if m:
            print(f"      [Debug] 命中 xAI 上下文策略: {m.group(1)}")
            return m.group(1).upper()
        
        # 策略3：放宽限制的连字符格式
        candidates = re.findall(r"([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", clean_text)
        for cand in candidates:
            if not re.search(r"[#&]", cand):  # 排除HTML实体干扰
                print(f"      [Debug] 命中 xAI 宽泛正则策略: {cand}")
                return cand.upper()
        
        # 策略4：通用6位数字
        for pat in [r">\s*(\d{6})\s*<", r"(?<![#&])\b(\d{6})\b"]:
            codes = re.findall(pat, content)
            for code in codes:
                if code != "177010":
                    print(f"      [Debug] 命中通用6位数字策略: {code}")
                    return code
        
        return None
    
    def wait_for_verification_code(self, email: str, email_token: str, timeout: int = 120) -> Optional[str]:
        """等待验证邮件并提取验证码"""
        print(f"  ⏳ 等待验证码 (最大 {timeout}s)...")
        
        # 记录旧邮件ID
        old_ids = set()
        try:
            old = self.fetch_emails_gptmail(email, email_token)
            if old:
                old_ids = {e.get("id") for e in old if isinstance(e, dict) and "id" in e}
                print(f"    已有 {len(old_ids)} 封旧邮件")
                
                # 检查旧邮件中是否已有验证码
                for item in old:
                    if not isinstance(item, dict):
                        continue
                    content = self.fetch_email_body_gptmail(item["id"], email_token)
                    code = self.extract_verification_code(content)
                    if code:
                        print(f"  ✅ 从旧邮件中提取到验证码: {code}")
                        return code
        except Exception:
            pass
        
        start = time.time()
        poll_count = 0
        while time.time() - start < timeout:
            poll_count += 1
            try:
                emails = self.fetch_emails_gptmail(email, email_token)
                if emails:
                    if poll_count <= 3:
                        print(f"    第{poll_count}次轮询: 收到 {len(emails)} 封邮件")
                    
                    for item in emails or []:
                        if not isinstance(item, dict):
                            continue
                        if item.get("id") in old_ids:
                            continue
                        
                        msg_id = item.get("id")
                        subject = item.get("subject", "无标题")
                        from_addr = (item.get("from") or {}).get("address", "未知")
                        print(f"    📩 新邮件: from={from_addr[:40]}, subject={subject[:40]}")
                        
                        content = self.fetch_email_body_gptmail(msg_id, email_token)
                        code = self.extract_verification_code(content)
                        if code:
                            print(f"  ✅ 验证码: {code}")
                            return code
                        else:
                            print(f"    ⚠️ 未从此邮件中提取到验证码")
                            # 尝试从标题提取
                            m = re.search(r"([A-Z0-9]{3,4}-[A-Z0-9]{3,4})", subject)
                            if m:
                                print(f"  ✅ 从标题提取到验证码: {m.group(1)}")
                                return m.group(1)
            except Exception as e:
                print(f"    ⚠️ 轮询异常: {e}")
            
            time.sleep(3)
        
        print("  ⏰ 等待验证码超时")
        return None
    
    def get_email_and_token(self) -> Tuple[Optional[str], Optional[str]]:
        """获取邮箱和token"""
        return self.create_temp_email_gptmail()
    
    def reset_session(self):
        """重置会话"""
        if self.session:
            try:
                self.session.close()
            except:
                pass
        self.session = None
        self.current_fp = None


def main():
    """测试邮箱服务"""
    print("🎯 测试优化的邮箱服务")
    print("=" * 50)
    
    service = OptimizedEmailService()
    
    try:
        # 创建邮箱
        email, token = service.get_email_and_token()
        if email and token:
            print(f"✅ 邮箱创建成功: {email}")
            
            # 测试获取邮件
            emails = service.fetch_emails_gptmail(email, token)
            print(f"📧 邮件数量: {len(emails)}")
            
            print("✅ 邮箱服务测试完成")
        else:
            print("❌ 邮箱创建失败")
    
    except Exception as e:
        print(f"❌ 测试失败: {e}")
    
    finally:
        service.reset_session()


if __name__ == "__main__":
    main()
