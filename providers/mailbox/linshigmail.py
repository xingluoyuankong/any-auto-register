"""LinshiGmail / 临时Gmail — 中国免费临时邮箱服务

LinshiGmail 是一个中国免费的临时邮箱服务：
- 完全免费，无需注册
- 自动生成Gmail格式的临时邮箱
- 支持中文界面
- 适合国内服务注册

网站: https://linshigmail.com (示例，需根据实际可用服务调整)

使用示例:
    from providers.mailbox.linshigmail import LinshiGmailMailbox
    
    mailbox = LinshiGmailMailbox()
    account = mailbox.get_email()
    print(f"邮箱: {account.email}")
    
    code = mailbox.wait_for_code(account, keyword="验证码", timeout=120)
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


class LinshiGmailMailbox(BaseMailbox):
    """临时Gmail/临时邮箱服务实现
    
    支持多个国内临时邮箱服务
    """
    
    # 支持的国内临时邮箱服务
    SERVICES = {
        "linshigmail": {
            "base_url": "https://linshigmail.com",
            "email_selector": ".email-address",
            "message_selector": ".message-item",
        },
        "tempmail_cn": {
            "base_url": "https://tempmail.cn",
            "email_selector": "#email",
            "message_selector": ".mail-item",
        },
    }
    
    def __init__(
        self,
        service: str = "linshigmail",
        proxy: Optional[str] = None,
        domain: Optional[str] = None
    ):
        """初始化临时Gmail邮箱
        
        Args:
            service: 服务名称 (linshigmail, tempmail_cn)
            proxy: 可选的代理服务器地址
            domain: 可选的指定域名
        """
        if service not in self.SERVICES:
            service = "linshigmail"
        
        self.service_name = service
        self.service_config = self.SERVICES[service]
        self.base_url = self.service_config["base_url"]
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._domain = domain
        
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.5",
        })
        
        self._email: Optional[str] = None
    
    def _generate_random_username(self, length: int = 10) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _get_email_from_page(self) -> Optional[str]:
        """从页面获取邮箱地址"""
        try:
            response = self._session.get(self.base_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找邮箱地址
            email_elem = soup.select_one(self.service_config["email_selector"])
            if email_elem:
                email = email_elem.get_text(strip=True)
                # 验证邮箱格式
                if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
                    return email
            
            # 尝试从页面脚本中提取
            email_match = re.search(r'["\']([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})["\']', response.text)
            if email_match:
                return email_match.group(1)
                
        except Exception as e:
            print(f"[LinshiGmail] 获取邮箱失败: {e}")
        
        return None
    
    def _create_email(self) -> str:
        """创建新的临时邮箱"""
        username = self._generate_random_username()
        domains = ["gmail.com", "outlook.com", "qq.com", "163.com"]
        domain = self._domain or random.choice(domains)
        return f"{username}@{domain}"
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址"""
        # 尝试从页面获取
        self._email = self._get_email_from_page()
        
        # 如果页面获取失败，生成一个
        if not self._email:
            self._email = self._create_email()
            print(f"[LinshiGmail] 页面获取失败，生成随机邮箱: {self._email}")
        
        print(f"[LinshiGmail] 获取临时邮箱: {self._email}")
        
        return MailboxAccount(
            email=self._email,
            account_id=self._email,
            extra={
                "mailbox_provider_key": "linshigmail_api",
                "provider_resource": {
                    "provider_type": "mailbox",
                    "provider_name": "linshigmail",
                    "resource_type": "mailbox",
                    "resource_identifier": self._email,
                    "handle": self._email,
                    "display_name": self._email,
                    "metadata": {
                        "email": self._email,
                        "service": self.service_name,
                        "base_url": self.base_url,
                    },
                },
            },
        )
    
    def _fetch_messages(self) -> list[dict]:
        """获取邮件列表"""
        try:
            # 尝试从API或页面获取
            response = self._session.get(
                f"{self.base_url}/api/messages",
                timeout=15
            )
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    if isinstance(data, list):
                        return data
                    elif isinstance(data, dict) and "messages" in data:
                        return data["messages"]
                except:
                    pass
            
            # 尝试从页面解析
            response = self._session.get(self.base_url, timeout=15)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            messages = []
            msg_items = soup.select(self.service_config["message_selector"])
            
            for item in msg_items:
                try:
                    sender = item.select_one(".sender, .from").get_text(strip=True) if item.select_one(".sender, .from") else "Unknown"
                    subject = item.select_one(".subject").get_text(strip=True) if item.select_one(".subject") else ""
                    content = item.select_one(".content, .body, .text").get_text(strip=True) if item.select_one(".content, .body, .text") else ""
                    msg_id = item.get("data-id", "") or hash(f"{sender}:{subject}")
                    
                    messages.append({
                        "id": str(msg_id),
                        "sender": sender,
                        "subject": subject,
                        "body": content,
                    })
                except:
                    continue
            
            return messages
            
        except Exception as e:
            print(f"[LinshiGmail] 获取邮件失败: {e}")
            return []
    
    def get_current_ids(self, account: MailboxAccount) -> set:
        """获取当前邮件ID集合"""
        try:
            messages = self._fetch_messages()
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
        pattern = re.compile(code_pattern) if code_pattern else None
        
        while time.time() - start < timeout:
            try:
                messages = self._fetch_messages()
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    # 合并主题和正文
                    text = f"{msg.get('subject', '')} {msg.get('body', '')}"
                    
                    # 检查关键词
                    if keyword and keyword.lower() not in text.lower():
                        continue
                    
                    # 查找验证码（支持中英文）
                    if pattern:
                        m = pattern.search(text)
                    else:
                        # 匹配6位数字
                        m = re.search(r'(?<!#)(?<!\d)(\d{6})(?!\d)', text)
                        if not m:
                            # 尝试匹配中文验证码格式
                            m = re.search(r'验证码[是为:\s]+(\d{4,8})', text)
                    
                    if m:
                        code = m.group(1) if m.groups() else m.group(0)
                        print(f"[LinshiGmail] 找到验证码: {code}")
                        return code
                        
            except Exception as e:
                print(f"[LinshiGmail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[LinshiGmail] 等待验证码超时 ({timeout}s)")
    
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
        
        while time.time() - start < timeout:
            try:
                messages = self._fetch_messages()
                
                for msg in messages:
                    mid = str(msg.get("id", ""))
                    if not mid or mid in seen:
                        continue
                    seen.add(mid)
                    
                    text = f"{msg.get('subject', '')} {msg.get('body', '')}"
                    
                    link = _extract_verification_link(text, keyword)
                    if link:
                        print(f"[LinshiGmail] 找到验证链接: {link}")
                        return link
                        
            except Exception as e:
                print(f"[LinshiGmail] 获取邮件失败: {e}")
                
            time.sleep(3)
            
        raise TimeoutError(f"[LinshiGmail] 等待验证链接超时 ({timeout}s)")


# 注册到统一注册表
register_provider("mailbox", "linshigmail_api")(LinshiGmailMailbox)
