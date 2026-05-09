"""Temp-Mail.io — 免费临时邮箱服务

Temp-Mail.io 是一个完全免费的临时邮箱服务：
- 完全免费，无需注册
- 支持自定义邮箱地址
- 有效期可配置
- 简单的REST API

网站: https://temp-mail.io
API文档: https://temp-mail.io/api

使用示例:
    from providers.mailbox.tempmail_io import TempMailIoMailbox
    
    mailbox = TempMailIoMailbox()
    account = mailbox.get_email()
    print(f"邮箱: {account.email}")
    
    code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
    print(f"验证码: {code}")
"""
from core.base_mailbox import BaseMailbox, MailboxAccount
from providers.registry import register_provider
import requests
import re
import time
import random
import string
from typing import Optional


class TempMailIoMailbox(BaseMailbox):
    """Temp-Mail.io 免费临时邮箱实现"""
    
    API_BASE = "https://temp-mail.io/api"
    
    # 可用域名
    DOMAINS = [
        "temp-mail.io",
        "10minutemail.org",
        "throwaway.email",
        "temp-mail.org",
        "guerrillamail.org",
        "maildrop.cc",
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
        """初始化 Temp-Mail.io 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._domain = domain
        
    def _generate_random_username(self, length: int = 12) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _make_request(self, endpoint: str, params: dict = None, method: str = "GET") -> dict:
        """发送API请求"""
        try:
            url = f"{self.API_BASE}/{endpoint}"
            
            if method == "GET":
                response = requests.get(
                    url,
                    params=params or {},
                    proxies=self.proxy,
                    timeout=15
                )
            else:
                response = requests.post(
                    url,
                    json=params or {},
                    proxies=self.proxy,
                    timeout=15
                )
            
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Temp-Mail.io API请求失败: {e}")
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址"""
        # 选择域名
        if self._domain and self._domain in self.DOMAINS:
            domain = self._domain
        else:
            domain = random.choice(self.DOMAINS)
        
        # 生成随机用户名
        username = self._generate_random_username()
        self._email = f"{username}@{domain}"
        
        try:
            # 创建邮箱
            result = self._make_request("create", {
                "email": self._email
            }, method="POST")
            
            if result.get("success"):
                print(f"[TempMailIo] 生成临时邮箱: {self._email}")
            else:
                print(f"[TempMailIo] 创建邮箱警告: {result.get('message', '未知错误')}")
                
        except Exception as e:
            print(f"[TempMailIo] 创建邮箱警告: {e}，将使用邮箱直接访问")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._email,
            extra={
                "mailbox_provider_key": "tempmail_io_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "tempmail_io",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "domain": domain,
                    },
                },
            },
        )
    
    def _get_messages(self, email: str) -> list[dict]:
        """获取邮件列表"""
        try:
            result = self._make_request("messages", {"email": email})
            
            if isinstance(result, dict) and "messages" in result:
                return result["messages"]
            elif isinstance(result, list):
                return result
        except Exception as e:
            print(f"[TempMailIo] 获取邮件失败: {e}")
        return []
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合"""
        try:
            messages = self._get_messages(account.email)
            return {str(m.get("id", "")) for m in messages if m.get("id")}
        except Exception:
            pass
        return set()
    
    def wait_for_code(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None,
        code_pattern: Optional[str] = None
    ) -> str:
        """等待并返回验证码"""
        from core.base_mailbox import _extract_verification_link
        
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        email = account.email
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(email)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 合并主题和正文
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('content', '')}"
                    
                    # 检查关键词
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    
                    # 查找验证码
                    if pattern:
                        m = pattern.search(text)
                    else:
                        m = re.search(r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                    
                    if m:
                        code = m.group(1) if m.groups() else m.group(0)
                        print(f"[TempMailIo] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[TempMailIo] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[TempMailIo] 等待验证码超时 ({timeout}s)")
    
    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None
    ) -> str:
        """等待并返回验证链接"""
        from core.base_mailbox import _extract_verification_link
        
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        email = account.email
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(email)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('content', '')}"
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[TempMailIo] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[TempMailIo] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[TempMailIo] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "tempmail_io_api")(TempMailIoMailbox)
