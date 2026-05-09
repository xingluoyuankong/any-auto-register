"""Nada.email / Getnada — 免费临时邮箱API

Nada.email (原Getnada) 提供免费临时邮箱服务：
- 完全免费，无需注册
- 自动生成随机邮箱地址
- 支持多域名
- 简单的REST API
- 邮件保存一定时间

网站: https://getnada.com / https://nada.email

使用示例:
    from providers.mailbox.nada_email import NadaEmailMailbox
    
    mailbox = NadaEmailMailbox()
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


class NadaEmailMailbox(BaseMailbox):
    """Nada.email / Getnada 免费临时邮箱实现"""
    
    API_BASE = "https://nada.email/api/v1"
    
    # 可用域名列表
    DOMAINS = [
        "getnada.com",
        "nada.email",
        "nada.ltd",
        "burnermail.io",
        "tmpmail.org",
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
        """初始化 NadaEmail 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._token: Optional[str] = None
        self._domain = domain
        
    def _generate_random_username(self, length: int = 12) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _make_request(self, endpoint: str, method: str = "GET", data: Optional[dict] = None) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint}"
        try:
            if method == "GET":
                response = requests.get(url, proxies=self.proxy, timeout=15)
            elif method == "POST":
                response = requests.post(url, json=data, proxies=self.proxy, timeout=15)
            else:
                raise ValueError(f"不支持的HTTP方法: {method}")
            
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"NadaEmail API请求失败: {e}")
    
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
        
        # 创建邮箱（某些实现需要调用API创建）
        try:
            result = self._make_request("inboxes", "POST", {"address": self._email})
            self._token = result.get("token") or result.get("id") or self._email
        except Exception as e:
            # 如果API调用失败，使用邮箱作为token
            print(f"[NadaEmail] API创建警告: {e}，将使用邮箱直接访问")
            self._token = self._email
        
        print(f"[NadaEmail] 生成临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._token,
            extra={
                "mailbox_provider_key": "nada_email_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "nada_email",
                    "resource_type": "mailbox",
                    "resource_identifier": self._token,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "token": self._token,
                        "domain": domain,
                    },
                },
            },
        )
    
    def _get_inbox_messages(self, token: str) -> list[dict]:
        """获取收件箱邮件列表"""
        try:
            result = self._make_request(f"inboxes/{token}/messages")
            if isinstance(result, list):
                return result
            elif isinstance(result, dict) and "messages" in result:
                return result["messages"]
        except Exception as e:
            print(f"[NadaEmail] 获取邮件失败: {e}")
        return []
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合"""
        try:
            messages = self._get_inbox_messages(account.account_id)
            return {str(m.get("id")) for m in messages if m.get("id")}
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
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        token = account.account_id
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                messages = self._get_inbox_messages(token)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 合并主题和正文
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('text', '')}"
                    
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
                        print(f"[NadaEmail] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[NadaEmail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[NadaEmail] 等待验证码超时 ({timeout}s)")
    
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
        token = account.account_id
        
        while time.time() - start < timeout:
            try:
                messages = self._get_inbox_messages(token)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('text', '')} {msg.get('html', '')}"
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[NadaEmail] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[NadaEmail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[NadaEmail] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "nada_email_api")(NadaEmailMailbox)
