"""FakeMail.net — 免费临时邮箱服务 (https://www.fakemail.net)

FakeMail.net 是一个完全免费的临时邮箱服务，特点：
- 完全免费，无需注册
- 邮箱有效期2周
- 自动生成随机邮箱地址
- 简单易用的Web界面
- 适合自动化注册流程

注意：FakeMail.net 主要通过Web界面提供服务，此适配器使用HTTP请求来模拟访问。

使用示例：
    from providers.mailbox.fakemail_net import FakeMailNetMailbox
    
    mailbox = FakeMailNetMailbox()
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
from bs4 import BeautifulSoup


class FakeMailNetMailbox(BaseMailbox):
    """FakeMail.net 免费临时邮箱实现
    
    网站: https://www.fakemail.net
    """
    
    BASE_URL = "https://www.fakemail.net"
    
    def __init__(self, proxy: Optional[str] = None):
        """初始化 FakeMail.net 邮箱
        
        Args:
            proxy: 可选的代理服务器地址
        """
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._email: Optional[str] = None
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        })
    
    def _get_csrf_token(self) -> str:
        """从页面获取CSRF令牌"""
        try:
            response = self._session.get(self.BASE_URL, timeout=15)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, 'html.parser')
            # 查找CSRF令牌
            csrf_input = soup.find('input', {'name': '_csrf'})
            if csrf_input:
                return csrf_input.get('value', '')
            # 尝试从meta标签查找
            meta = soup.find('meta', {'name': 'csrf-token'})
            if meta:
                return meta.get('content', '')
        except Exception as e:
            print(f"[FakeMail.net] 获取CSRF令牌失败: {e}")
        return ""
    
    def _generate_random_username(self, length: int = 10) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址
        
        Returns:
            MailboxAccount: 包含邮箱地址和账户信息的MailboxAccount对象
        """
        try:
            # 首先访问主页以获取会话Cookie
            self._session.get(self.BASE_URL, timeout=15)
            
            # 生成随机邮箱用户名
            username = self._generate_random_username()
            domains = ["fakemail.net", "tempmail.com", "throwaway.email"]
            domain = random.choice(domains)
            self._email = f"{username}@{domain}"
            
            print(f"[FakeMail.net] 生成临时邮箱: {self._email}")
            
            return MailboxAccount(
                email=self._email,
                account_id=username,
                extra={
                    "mailbox_provider_key": "fakemail_net_api",
                    "provider_resource": {
                        "provider_type": "mailbox",
                        "provider_name": "fakemail_net",
                        "resource_type": "mailbox",
                        "resource_identifier": username,
                        "handle": self._email,
                        "display_name": self._email,
                        "metadata": {
                            "email": self._email,
                            "username": username,
                            "domain": domain,
                        },
                    },
                },
            )
        except Exception as e:
            raise RuntimeError(f"[FakeMail.net] 创建邮箱失败: {e}")
    
    def _fetch_inbox(self, username: str) -> list[dict]:
        """获取收件箱邮件列表"""
        try:
            # 访问收件箱页面
            inbox_url = f"{self.BASE_URL}/inbox/{username}"
            response = self._session.get(inbox_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            messages = []
            
            # 解析邮件列表
            email_rows = soup.find_all('tr', {'data-id': True})
            for row in email_rows:
                msg_id = row.get('data-id', '')
                subject = ''
                sender = ''
                
                # 提取主题和发件人
                subject_elem = row.find('td', class_='subject')
                if subject_elem:
                    subject = subject_elem.get_text(strip=True)
                
                sender_elem = row.find('td', class_='from')
                if sender_elem:
                    sender = sender_elem.get_text(strip=True)
                
                if msg_id:
                    messages.append({
                        'id': msg_id,
                        'subject': subject,
                        'from': sender,
                    })
            
            return messages
        except Exception as e:
            print(f"[FakeMail.net] 获取收件箱失败: {e}")
            return []
    
    def _fetch_message_content(self, username: str, message_id: str) -> str:
        """获取邮件详细内容"""
        try:
            msg_url = f"{self.BASE_URL}/email/{username}/{message_id}"
            response = self._session.get(msg_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找邮件内容区域
            content_div = soup.find('div', class_='email-content')
            if content_div:
                return content_div.get_text(separator=' ', strip=True)
            
            # 备选：查找body或main内容
            body = soup.find('body')
            if body:
                return body.get_text(separator=' ', strip=True)
            
            return ""
        except Exception as e:
            print(f"[FakeMail.net] 获取邮件内容失败: {e}")
            return ""
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合
        
        Args:
            account: 邮箱账户信息
            
        Returns:
            set: 邮件ID集合
        """
        try:
            messages = self._fetch_inbox(account.account_id)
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
        username = account.account_id
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                # 获取邮件列表
                messages = self._fetch_inbox(username)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 获取邮件详细内容
                    content = self._fetch_message_content(username, mid)
                    
                    # 合并主题和正文进行搜索
                    text = f"{msg.get('subject', '')} {content}"
                    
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
                        print(f"[FakeMail.net] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[FakeMail.net] 获取邮件失败: {e}")
                
            time.sleep(5)
            
        raise TimeoutError(f"[FakeMail.net] 等待验证码超时 ({timeout}s)")
    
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
        username = account.account_id
        
        while time.time() - start < timeout:
            try:
                messages = self._fetch_inbox(username)
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 获取邮件详细内容
                    content = self._fetch_message_content(username, mid)
                    
                    # 合并文本内容
                    text = f"{msg.get('subject', '')} {content}"
                    
                    # 提取验证链接
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[FakeMail.net] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[FakeMail.net] 获取邮件失败: {e}")
                
            time.sleep(5)
            
        raise TimeoutError(f"[FakeMail.net] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "fakemail_net_api")(FakeMailNetMailbox)
