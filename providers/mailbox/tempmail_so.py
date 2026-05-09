"""TempMail.so — 免费临时邮箱API (https://tempmail.so/temp-mail-api)

TempMail.so 是一个提供临时邮箱服务的平台，特点：
- 免费额度可用
- 支持API Key认证
- 支持WebSocket实时推送
- 邮箱有效期10分钟
- 适合自动化注册流程

使用示例：
    from providers.mailbox.tempmail_so import TempMailSoMailbox
    
    # 免费模式（无需API Key）
    mailbox = TempMailSoMailbox()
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


class TempMailSoMailbox(BaseMailbox):
    """TempMail.so 临时邮箱实现
    
    API文档: https://tempmail.so/temp-mail-api
    """
    
    API_BASE = "https://api.tempmail.so"
    
    # 可用域名列表
    DOMAINS = [
        "tempmail.so",
        "tmpmail.org",
        "tempmail.ltd",
        "tempmail.io"
    ]
    
    def __init__(
        self, 
        proxy: Optional[str] = None, 
        api_key: Optional[str] = None,
        domain: Optional[str] = None
    ):
        """初始化 TempMail.so 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
            api_key: 可选的API Key（免费模式可不传）
            domain: 可选的指定域名，如果不指定则随机选择
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self.api_key = api_key
        self._email: Optional[str] = None
        self._token: Optional[str] = None
        self._specified_domain = domain
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        if self.api_key:
            self._session.headers.update({"Authorization": f"Bearer {self.api_key}"})
    
    def _generate_random_username(self, length: int = 10) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _make_request(
        self, 
        method: str, 
        endpoint: str, 
        params: Optional[dict] = None,
        json_data: Optional[dict] = None
    ) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint.lstrip('/')}"
        try:
            if method.upper() == "GET":
                response = self._session.get(url, params=params, timeout=15)
            elif method.upper() == "POST":
                response = self._session.post(url, json=json_data, timeout=15)
            else:
                raise ValueError(f"不支持的HTTP方法: {method}")
            
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"TempMail.so API请求失败: {e}")
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址
        
        Returns:
            MailboxAccount: 包含邮箱地址和账户信息的MailboxAccount对象
        """
        # 选择域名
        if self._specified_domain and self._specified_domain in self.DOMAINS:
            domain = self._specified_domain
        else:
            # 尝试从API获取可用域名
            try:
                result = self._make_request("GET", "/domains")
                if isinstance(result, list) and len(result) > 0:
                    domain = random.choice(result)
                else:
                    domain = random.choice(self.DOMAINS)
            except:
                domain = random.choice(self.DOMAINS)
        
        # 生成随机用户名
        username = self._generate_random_username()
        self._email = f"{username}@{domain}"
        
        # 创建邮箱
        try:
            result = self._make_request(
                "POST", "/inboxes",
                json_data={"address": self._email}
            )
            self._token = result.get("token") or result.get("id") or self._email
        except Exception as e:
            # 如果创建失败，仍然尝试使用生成的邮箱
            print(f"[TempMail.so] 创建邮箱警告: {e}，将使用生成的邮箱地址")
            self._token = self._email
        
        print(f"[TempMail.so] 生成临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._token,
            extra={
                "mailbox_provider_key": "tempmail_so_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "tempmail_so",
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
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合
        
        Args:
            account: 邮箱账户信息
            
        Returns:
            set: 邮件ID集合
        """
        try:
            token = account.account_id
            result = self._make_request(
                "GET", f"/inboxes/{token}/messages"
            )
            if isinstance(result, list):
                return {str(m.get("id")) for m in result if m.get("id")}
            elif isinstance(result, dict) and "messages" in result:
                return {str(m.get("id")) for m in result["messages"] if m.get("id")}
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
        token = account.account_id
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                # 获取邮件列表
                result = self._make_request(
                    "GET", f"/inboxes/{token}/messages"
                )
                
                messages = []
                if isinstance(result, list):
                    messages = result
                elif isinstance(result, dict) and "messages" in result:
                    messages = result["messages"]
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 合并主题和正文进行搜索
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('text', '')}"
                    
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
                        print(f"[TempMail.so] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[TempMail.so] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[TempMail.so] 等待验证码超时 ({timeout}s)")
    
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
        token = account.account_id
        
        while time.time() - start < timeout:
            try:
                result = self._make_request(
                    "GET", f"/inboxes/{token}/messages"
                )
                
                messages = []
                if isinstance(result, list):
                    messages = result
                elif isinstance(result, dict) and "messages" in result:
                    messages = result["messages"]
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 合并文本内容
                    text = f"{msg.get('subject', '')} {msg.get('body', '')} {msg.get('text', '')} {msg.get('html', '')}"
                    
                    # 提取验证链接
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[TempMail.so] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[TempMail.so] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[TempMail.so] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "tempmail_so_api")(TempMailSoMailbox)
