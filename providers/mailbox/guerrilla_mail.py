"""Guerrilla Mail — 免费临时邮箱服务

Guerrilla Mail 是一个流行的免费临时邮箱服务：
- 完全免费，无需注册
- 支持自定义邮箱地址
- 有效期15分钟
- 简单的REST API

网站: https://www.guerrillamail.com
API文档: https://docs.guerrillamail.com/

使用示例:
    from providers.mailbox.guerrilla_mail import GuerrillaMailMailbox
    
    mailbox = GuerrillaMailMailbox()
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


class GuerrillaMailMailbox(BaseMailbox):
    """Guerrilla Mail 免费临时邮箱实现"""
    
    API_BASE = "https://api.guerrillamail.com/ajax.php"
    
    # 可用域名
    DOMAINS = [
        "guerrillamail.com",
        "guerrillamail.net", 
        "guerrillamail.org",
        "sharklasers.com",
        "guerrillamail.de",
        "grr.la",
        "guerrillamail.biz",
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
        """初始化 Guerrilla Mail 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._sid_token: Optional[str] = None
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
    
    def _make_request(self, params: dict) -> dict:
        """发送API请求（官方 ajax.php 接口，需保留 session/cookie）"""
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
            result = self._make_request({
                "f": "get_email_address",
                "email_user": username,
                "sid_token": "new",
            })
            self._sid_token = result.get("sid_token")
            real_email = result.get("email_addr")
            if real_email:
                self._email = real_email

            # 注意：Guerrilla Mail 官方接口更偏向“用户名切换”而不是显式切换域名。
            # 如果返回邮箱与预期域名不一致，以服务端返回值为准，避免伪造不可收件地址。
            if not self._sid_token or not self._email:
                raise RuntimeError(f"Guerrilla Mail 返回数据异常: {result}")
        except Exception as e:
            raise RuntimeError(f"[GuerrillaMail] 创建邮箱失败: {e}")
        
        print(f"[GuerrillaMail] 生成临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._sid_token,
            extra={
                "mailbox_provider_key": "guerrilla_mail_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "guerrilla_mail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._sid_token,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "sid_token": self._sid_token,
                        "domain": domain,
                    },
                },
            },
        )
    
    def _get_messages(self, sid_token: str) -> list[dict]:
        """获取邮件列表"""
        try:
            result = self._make_request({
                "f": "check_email",
                "sid_token": sid_token,
                "seq": 0,
            })
            if isinstance(result, list):
                return result
            elif isinstance(result, dict) and "list" in result:
                return result["list"]
        except Exception as e:
            print(f"[GuerrillaMail] 获取邮件失败: {e}")
        return []
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合"""
        try:
            messages = self._get_messages(account.account_id)
            return {str(m.get("mail_id")) for m in messages if m.get("mail_id")}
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
        sid_token = account.account_id
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(sid_token)
                
                for msg in messages:
                    mid = str(msg.get("mail_id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 优先拉取完整正文，避免只靠摘要漏掉验证码/链接
                    detail = self._make_request({
                        "f": "fetch_email",
                        "sid_token": sid_token,
                        "email_id": mid,
                    })
                    text = f"{msg.get('mail_subject', '')} {msg.get('mail_excerpt', '')} {detail.get('mail_body', '')}"
                    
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
                        print(f"[GuerrillaMail] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[GuerrillaMail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[GuerrillaMail] 等待验证码超时 ({timeout}s)")
    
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
        sid_token = account.account_id
        
        while time.time() - start < timeout:
            try:
                messages = self._get_messages(sid_token)
                
                for msg in messages:
                    mid = str(msg.get("mail_id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    detail = self._make_request({
                        "f": "fetch_email",
                        "sid_token": sid_token,
                        "email_id": mid,
                    })
                    text = f"{msg.get('mail_subject', '')} {msg.get('mail_excerpt', '')} {detail.get('mail_body', '')}"
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[GuerrillaMail] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[GuerrillaMail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[GuerrillaMail] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "guerrilla_mail_api")(GuerrillaMailMailbox)
