"""MailDrop.cc — 免费临时邮箱服务

MailDrop.cc 是一个完全免费的临时邮箱服务：
- 完全免费，无需注册
- 支持自定义邮箱地址
- 实时邮件接收
- 简洁的Web界面
- 自动过期机制

网站: https://maildrop.cc/
API: 支持RESTful接口

使用示例:
    from providers.mailbox.maildrop_cc import MaildropCcProvider
    
    mailbox = MaildropCcProvider()
    account = mailbox.get_email()
    print(f"邮箱: {account.email}")
    
    code = mailbox.wait_for_code(account, keyword="verification", timeout=120)
    print(f"验证码: {code}")
"""
from __future__ import annotations

import requests
import re
import time
import random
import string
from typing import Optional

from core.base_mailbox import BaseMailbox, MailboxAccount
from providers.registry import register_provider


@register_provider("mailbox", "maildrop_cc_api")
class MaildropCcProvider(BaseMailbox):
    """MailDrop.cc 免费临时邮箱实现"""
    
    API_BASE = "https://api.maildrop.cc/graphql"
    WEB_BASE = "https://maildrop.cc"
    
    # Maildrop 官方开发接口按 mailbox(local-part) 查询，实际可用域名以 maildrop.cc 为主。
    DOMAINS = [
        "maildrop.cc",
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
        """初始化 MailDrop.cc 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._domain = domain
        self._session = requests.Session()
        
        if self.proxy:
            self._session.proxies.update(self.proxy)
        
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
        })
    
    def _generate_random_username(self, length: int = 10) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _make_request(self, query: str) -> dict:
        """发送 GraphQL 请求"""
        try:
            response = self._session.post(
                self.API_BASE,
                json={"query": query},
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            if data.get("errors"):
                raise RuntimeError(f"MailDrop.cc GraphQL错误: {data['errors']}")
            return data.get("data", {})
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"MailDrop.cc API请求失败: {e}")
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址"""
        domain = "maildrop.cc"
        username = self._generate_random_username()
        self._email = f"{username}@{domain}"
        print(f"[MaildropCc] 创建临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._email,
            extra={
                "mailbox_provider_key": "maildrop_cc_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "maildrop_cc",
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
            mailbox = email.split('@', 1)[0]
            safe_mailbox = mailbox.replace('\\', '\\\\').replace('"', '\\"')
            result = self._make_request('{ inbox(mailbox: "%s") { id mailfrom headerfrom subject date } }' % safe_mailbox)
            if isinstance(result, dict) and "inbox" in result:
                return result["inbox"]
        except Exception as e:
            print(f"[MaildropCc] 获取邮件失败: {e}")
        return []

    def _get_message_detail(self, email: str, message_id: str) -> dict:
        """鑾峰彇 Maildrop GraphQL 閭欢璇︽儏锛屽寘鎷鏂囥€?"""
        try:
            mailbox = email.split('@', 1)[0]
            safe_mailbox = mailbox.replace('\\', '\\\\').replace('"', '\\"')
            safe_id = str(message_id or "").replace('\\', '\\\\').replace('"', '\\"')
            if not safe_mailbox or not safe_id:
                return {}
            result = self._make_request(
                '{ message(mailbox: "%s", id: "%s") { id mailfrom headerfrom subject date data html } }'
                % (safe_mailbox, safe_id)
            )
            if isinstance(result, dict) and isinstance(result.get("message"), dict):
                return result["message"]
        except Exception as e:
            print(f"[MaildropCc] 鑾峰彇閭欢璇︽儏澶辫触: {e}")
        return {}
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合"""
        try:
            messages = self._get_messages(account.email)
            return {str(m.get("id", m.get("message_id", ""))) for m in messages if m.get("id") or m.get("message_id")}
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
                    # 尝试多种ID字段
                    mid = str(msg.get("id", msg.get("message_id", msg.get("hash", ""))))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # Maildrop 当前公开 GraphQL 文档可稳定拿到 id/mailfrom/subject。
                    # 正文接口未公开在现有文档中，因此此处先以主题为主，避免继续调用错误 REST API。
                    detail = self._get_message_detail(email, mid)
                    text = " ".join([
                        str(msg.get('subject', '')),
                        str(detail.get('data') or ''),
                        str(detail.get('html') or ''),
                    ])
                    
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
                        print(f"[MaildropCc] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[MaildropCc] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[MaildropCc] 等待验证码超时 ({timeout}s)")
    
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
                    mid = str(msg.get("id", msg.get("message_id", msg.get("hash", ""))))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    detail = self._get_message_detail(email, mid)
                    text = " ".join([
                        str(msg.get('subject', '')),
                        str(detail.get('data') or ''),
                        str(detail.get('html') or ''),
                    ])
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[MaildropCc] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[MaildropCc] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[MaildropCc] 等待验证链接超时 ({timeout}s)")
