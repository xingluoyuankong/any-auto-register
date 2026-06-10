"""Guerrilla Mail Free — 免费临时邮箱服务

Guerrilla Mail Free 是一个完全免费的临时邮箱服务：
- 完全免费，无需注册
- 基于Guerrilla Mail API
- 支持自定义邮箱地址
- 实时邮件接收
- 高可投递性

网站: https://www.guerrillamail.com/
API: 支持RESTful接口

使用示例:
    from providers.mailbox.guerrilla_mail_free import GuerrillaMailFreeProvider
    
    mailbox = GuerrillaMailFreeProvider()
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


@register_provider("mailbox", "guerrilla_mail_free_api")
class GuerrillaMailFreeProvider(BaseMailbox):
    """Guerrilla Mail Free 免费临时邮箱实现"""
    
    API_BASE = "https://api.guerrillamail.com/ajax.php"
    
    # 可用域名（实际创建后以服务端返回地址为准）
    DOMAINS = [
        "guerrillamail.com",
        "guerrillamail.de",
        "guerrillamail.net",
        "sharklasers.com",
        "grr.la",
        "guerrillamail.biz",
        "guerrillamail.org",
        "guerrillamail.info",
        "spam4.me",
        "guerrillamail.co",
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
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
    
    def _make_request(self, params: dict = None) -> dict:
        params = {
            "ip": "127.0.0.1",
            "agent": "Mozilla_Firefox_57_0",
            **(params or {}),
        }
        try:
            response = self._session.get(
                self.API_BASE,
                params=params,
                timeout=15
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Guerrilla Mail API请求失败: {e}")
    
    def get_email(self) -> MailboxAccount:
        try:
            result = self._make_request({
                "f": "get_email_address",
            })
            self._email = result.get("email_addr")
            sid_token = result.get("sid_token")
            if not self._email or not sid_token:
                raise RuntimeError(f"Guerrilla Mail Free 返回数据异常: {result}")
            print(f"[GuerrillaMailFree] 创建临时邮箱: {self._email}")
        except Exception as e:
            raise RuntimeError(f"[GuerrillaMailFree] 创建邮箱失败: {e}")
        
        return MailboxAccount(
            email=self._email,
            account_id=sid_token,
            extra={
                "mailbox_provider_key": "guerrilla_mail_free_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "guerrilla_mail_free",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "domain": self._email.split('@', 1)[1] if '@' in self._email else '',
                        "sid_token": sid_token,
                    },
                },
            },
        )
    
    def _get_messages(self, sid_token: str) -> list[dict]:
        try:
            result = self._make_request({
                "f": "check_email",
                "sid_token": sid_token,
                "seq": "0"
            })
            
            if isinstance(result, dict) and "list" in result:
                return result["list"]
            elif isinstance(result, list):
                return result
        except Exception as e:
            print(f"[GuerrillaMailFree] 获取邮件失败: {e}")
        return []
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        try:
            messages = self._get_messages(account.account_id)
            return {str(m.get("id", m.get("mail_id", ""))) for m in messages if m.get("id") or m.get("mail_id")}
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
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        sid_token = account.account_id
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(sid_token)
                
                for msg in messages:
                    mid = str(msg.get("id", msg.get("mail_id", "")))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    detail = self._make_request({
                        "f": "fetch_email",
                        "sid_token": sid_token,
                        "email_id": mid,
                    })
                    text = f"{msg.get('mail_subject', msg.get('subject', ''))} {msg.get('mail_excerpt', '')} {detail.get('mail_body', '')}"
                    
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    
                    if pattern:
                        m = pattern.search(text)
                    else:
                        m = re.search(r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                    
                    if m:
                        code = m.group(1) if m.groups() else m.group(0)
                        print(f"[GuerrillaMailFree] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[GuerrillaMailFree] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[GuerrillaMailFree] 等待验证码超时 ({timeout}s)")
    
    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None
    ) -> str:
        from core.base_mailbox import _extract_verification_link
        
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        sid_token = account.account_id
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(sid_token)
                
                for msg in messages:
                    mid = str(msg.get("id", msg.get("mail_id", "")))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    detail = self._make_request({
                        "f": "fetch_email",
                        "sid_token": sid_token,
                        "email_id": mid,
                    })
                    text = f"{msg.get('mail_subject', msg.get('subject', ''))} {msg.get('mail_excerpt', '')} {detail.get('mail_body', '')}"
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[GuerrillaMailFree] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[GuerrillaMailFree] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[GuerrillaMailFree] 等待验证链接超时 ({timeout}s)")
