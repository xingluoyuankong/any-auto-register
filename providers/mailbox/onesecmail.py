"""1SecMail — 免费临时邮箱API (https://www.1secmail.com/api/)

1SecMail 是一个完全免费的临时邮箱服务，特点：
- 无需注册或API Key
- 自动生成随机邮箱地址
- 支持多种域名选择
- 通过REST API获取邮件
- 适合自动化注册流程

使用示例：
    from providers.mailbox.onesecmail import OneSecMailMailbox
    
    mailbox = OneSecMailMailbox()
    account = mailbox.get_email()
    print(f"邮箱地址: {account.email}")
    
    # 等待验证码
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


class OneSecMailMailbox(BaseMailbox):
    """1SecMail 免费临时邮箱实现
    
    API文档: https://www.1secmail.com/api/
    """
    
    API_BASE = "https://www.1secmail.com/api/v1"
    
    # 可用域名列表
    DOMAINS = [
        "1secmail.com",
        "1secmail.net", 
        "1secmail.org",
        "wwjmp.com",
        "xojxe.com",
        "yoggm.com"
    ]
    
    def __init__(self, proxy: Optional[str] = None, domain: Optional[str] = None):
        """初始化 1SecMail 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名，如果不指定则随机选择
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._login: Optional[str] = None
        self._domain: Optional[str] = None
        self._specified_domain = domain
        
    def _generate_random_login(self, length: int = 10) -> str:
        """生成随机登录名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _make_request(self, endpoint: str, params: Optional[dict] = None) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint}"
        try:
            response = requests.get(
                url,
                params=params,
                proxies=self.proxy,
                timeout=15
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"1SecMail API请求失败: {e}")
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址
        
        Returns:
            MailboxAccount: 包含邮箱地址和账户信息的MailboxAccount对象
        """
        # 选择域名
        if self._specified_domain and self._specified_domain in self.DOMAINS:
            self._domain = self._specified_domain
        else:
            self._domain = random.choice(self.DOMAINS)
        
        # 生成随机登录名
        self._login = self._generate_random_login()
        self._email = f"{self._login}@{self._domain}"

        # 1SecMail 当前对本环境直连 API 返回 403，不能再伪造“可用邮箱”继续让上层等待超时。
        try:
            self._make_request(f"?action=getMessages&login={self._login}&domain={self._domain}")
        except Exception as e:
            raise RuntimeError(f"[1SecMail] 服务当前不可用，API 无法访问: {e}")
        
        print(f"[1SecMail] 生成临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=f"{self._login}:{self._domain}",
            extra={
                "mailbox_provider_key": "onesecmail_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "onesecmail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "login": self._login,
                        "domain": self._domain,
                    },
                },
            },
        )
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合
        
        Args:
            account: 邮箱账户信息
            
        Returns:
            set: 邮件ID集合
        """
        try:
            login, domain = account.account_id.split(":", 1)
            messages = self._make_request(
                f"?action=getMessages&login={login}&domain={domain}"
            )
            if isinstance(messages, list):
                return {str(m.get("id")) for m in messages if m.get("id")}
        except Exception:
            pass
        return set()
    
    def _fetch_message_content(self, login: str, domain: str, message_id: str) -> dict:
        """获取邮件详细内容"""
        return self._make_request(
            f"?action=readMessage&login={login}&domain={domain}&id={message_id}"
        )
    
    def wait_for_code(
        self, 
        account: MailboxAccount, 
        keyword: str = "",
        timeout: int = 120, 
        before_ids: Optional[set] = None,
        code_pattern: Optional[str] = None
    ) -> str:
        """等待并返回验证码
        
        Args:
            account: 邮箱账户信息
            keyword: 邮件内容关键词筛选
            timeout: 超时时间（秒）
            before_ids: 之前已经检查过的邮件ID集合
            code_pattern: 自定义验证码匹配正则表达式
            
        Returns:
            str: 验证码
            
        Raises:
            TimeoutError: 超过超时时间未找到验证码
        """
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        
        login, domain = account.account_id.split(":", 1)
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                # 获取邮件列表
                messages = self._make_request(
                    f"?action=getMessages&login={login}&domain={domain}"
                )
                
                if isinstance(messages, list):
                    for msg in messages:
                        mid = str(msg.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        
                        # 获取邮件详细内容
                        content = self._fetch_message_content(login, domain, mid)
                        
                        # 合并主题和正文进行搜索
                        text = f"{msg.get('subject', '')} {content.get('textBody', '')} {content.get('htmlBody', '')}"
                        
                        # 检查关键词
                        if keyword and keyword.lower() not in text.lower():
                            continue
                        
                        # 查找验证码
                        if pattern:
                            m = pattern.search(text)
                        else:
                            # 默认匹配6位数字验证码
                            m = re.search(r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                        
                        if m:
                            code = m.group(1) if m.groups() else m.group(0)
                            print(f"[1SecMail] 找到验证码: {code}")
                            return code
                            
            except Exception as e:
                print(f"[1SecMail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[1SecMail] 等待验证码超时 ({timeout}s)")
    
    def wait_for_link(
        self,
        account: MailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None
    ) -> str:
        """等待并返回验证链接
        
        Args:
            account: 邮箱账户信息
            keyword: 邮件内容关键词筛选
            timeout: 超时时间（秒）
            before_ids: 之前已经检查过的邮件ID集合
            
        Returns:
            str: 验证链接URL
            
        Raises:
            TimeoutError: 超过超时时间未找到验证链接
        """
        from core.base_mailbox import _extract_verification_link
        
        seen = set(before_ids) if before_ids else set()
        start = time.time()
        login, domain = account.account_id.split(":", 1)
        
        while time.time() - start < timeout:
            try:
                messages = self._make_request(
                    f"?action=getMessages&login={login}&domain={domain}"
                )
                
                if isinstance(messages, list):
                    for msg in messages:
                        mid = str(msg.get("id", ""))
                        if not mid or mid in seen:
                            continue
                        seen.add(mid)
                        
                        # 获取邮件详细内容
                        content = self._fetch_message_content(login, domain, mid)
                        
                        # 合并文本内容
                        text = f"{msg.get('subject', '')} {content.get('textBody', '')} {content.get('htmlBody', '')}"
                        
                        # 提取验证链接
                        link = _extract_verification_link(text, keyword)
                        if link:
                            print(f"[1SecMail] 找到验证链接: {link}")
                            return link
                            
            except Exception as e:
                print(f"[1SecMail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[1SecMail] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "onesecmail_api")(OneSecMailMailbox)
