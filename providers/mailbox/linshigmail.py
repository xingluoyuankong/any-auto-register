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
import hashlib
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
            "email_selector": "#active-mail",
            "message_selector": "table tbody tr",
        },
        "tempmail_cn": {
            "base_url": "https://tempmail.cn",
            "email_selector": "#active-mail, #email",
            "message_selector": "table tbody tr",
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
        self._pbox: Optional[str] = None
        self._box: Optional[str] = None
    
    def _generate_random_username(self, length: int = 10) -> str:
        """生成随机用户名"""
        return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))
    
    def _extract_runtime_tokens(self, html: str) -> None:
        """从首页脚本中提取运行时参数。"""
        try:
            pbox_match = re.search(r"var\s+pbox\s*=\s*['\"]([^'\"]+)['\"]", html)
            box_match = re.search(r"var\s+box\s*=\s*['\"]([^'\"]+)['\"]", html)
            if pbox_match:
                self._pbox = pbox_match.group(1).strip()
            if box_match:
                self._box = box_match.group(1).strip()
        except Exception:
            pass

    def _get_email_from_page(self) -> Optional[str]:
        """从页面获取邮箱地址"""
        try:
            response = self._session.get(self.base_url, timeout=15)
            response.raise_for_status()
            self._extract_runtime_tokens(response.text)
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 优先从真实当前邮箱输入框读取 value
            email_elem = soup.select_one(self.service_config["email_selector"])
            if email_elem:
                raw = (email_elem.get("value") or email_elem.get_text(strip=True) or "").strip()
                if re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', raw):
                    return raw
            
            # 兜底：从页面中抽取第一个邮箱
            email_match = re.search(r'([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', response.text)
            if email_match:
                return email_match.group(1)
                
        except Exception as e:
            print(f"[LinshiGmail] 获取邮箱失败: {e}")
        
        return None
    
    def _create_email(self) -> str:
        """创建新的临时邮箱。

        注意：LinshiGmail provider 只有在拿到服务端真实分配的受控邮箱时才可用。
        这里禁止再伪造随机公共邮箱（如 163/qq/gmail），否则注册链会把验证码发往一个
        与当前 provider 毫无收件关系的地址，后续 wait_for_code 注定超时。
        """
        raise RuntimeError(
            "LinshiGmail 未能从页面获取真实受控邮箱，已禁止回退为随机公共邮箱。"
            "该 provider 当前不能安全用于注册，请切换到其他可验证收件链路的邮箱服务。"
        )
    
    def get_email(self) -> MailboxAccount:
        """获取一个新的临时邮箱地址"""
        # 同一 mailbox 实例内优先复用已成功拿到的受控邮箱，
        # 避免上一步已拿到邮箱、重试时又重新抓首页导致拿不到邮箱而直接失败。
        if self._email:
            print(f"[LinshiGmail] 复用已获取临时邮箱: {self._email}")
        else:
            # 尝试从页面获取
            self._email = self._get_email_from_page()
        
        # 如果页面获取失败，则直接失败，禁止伪造随机公共邮箱
        if not self._email:
            raise RuntimeError(
                "LinshiGmail 页面未返回可收件的真实邮箱地址；"
                "为了避免生成无法收信的随机公共邮箱，当前 provider 已拒绝继续。"
            )
        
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
                        "session_cookies": self._session.cookies.get_dict(),
                        "pbox": self._pbox,
                        "box": self._box,
                    },
                },
            },
        )
    
    def _trigger_refresh(self) -> None:
        """按站点真实前端逻辑触发一次收件刷新。"""
        if not self._pbox or not self._box:
            return
        try:
            self._session.post(
                f"{self.base_url}/index/index/trigger.html",
                data={"pbox": self._pbox, "box": self._box},
                headers={
                    "X-Requested-With": "XMLHttpRequest",
                    "Referer": f"{self.base_url}/",
                },
                timeout=15,
            )
        except Exception as e:
            print(f"[LinshiGmail] trigger 刷新失败: {e}")

    def _fetch_detail_text(self, detail_url: str) -> str:
        """抓取详情页正文文本。

        站点当前更偏服务端渲染，先采用宽松 DOM/全文本提取策略，
        一旦列表中出现真实详情链接即可自动跟进抓正文。
        """
        if not detail_url:
            return ""
        try:
            response = self._session.get(detail_url, timeout=15)
            response.raise_for_status()
            self._extract_runtime_tokens(response.text)
            soup = BeautifulSoup(response.text, 'html.parser')

            candidates = [
                '#mail-content',
                '.mail-content',
                '.content',
                '.mail-body',
                '.panel-body',
                '.article',
                'main',
                'article',
                'body',
            ]
            for sel in candidates:
                node = soup.select_one(sel)
                if node:
                    text = ' '.join(node.get_text(' ', strip=True).split())
                    if text:
                        return text

            return ' '.join(soup.get_text(' ', strip=True).split())
        except Exception as e:
            print(f"[LinshiGmail] 获取详情页失败: {e}")
            return ""

    def _fetch_messages(self) -> list[dict]:
        """获取邮件列表。

        当前站点更像服务端渲染 + 自动刷新表格，而不是旧实现假设的 /api/messages。
        这里优先直接解析首页表格 DOM。
        """
        try:
            # 先拉首页，提取当前 session 绑定的运行时参数
            bootstrap = self._session.get(self.base_url, timeout=15)
            bootstrap.raise_for_status()
            self._extract_runtime_tokens(bootstrap.text)
            self._trigger_refresh()

            response = self._session.get(self.base_url, timeout=15)
            response.raise_for_status()
            self._extract_runtime_tokens(response.text)
            soup = BeautifulSoup(response.text, 'html.parser')

            messages = []
            rows = soup.select(self.service_config["message_selector"])
            for row in rows:
                try:
                    cols = row.select('td')
                    if len(cols) < 3:
                        continue
                    text = ' '.join(row.get_text(' ', strip=True).split())
                    if not text or '正在接收邮件' in text or '秒后自动刷新' in text or '在线接收短信验证码' in text:
                        continue

                    sender = cols[0].get_text(' ', strip=True) if len(cols) > 0 else 'Unknown'
                    subject = cols[1].get_text(' ', strip=True) if len(cols) > 1 else ''
                    received_at = cols[2].get_text(' ', strip=True) if len(cols) > 2 else ''

                    detail_link = row.select_one('a[href]')
                    href = (detail_link.get('href') or '').strip() if detail_link else ''
                    if href and href.startswith('/'):
                        href = self.base_url.rstrip('/') + href

                    body = text
                    detail_text = self._fetch_detail_text(href) if href else ''
                    if detail_text:
                        body = detail_text

                    msg_id_seed = href or f"{sender}|{subject}|{received_at}|{body}"
                    msg_id = hashlib.md5(msg_id_seed.encode('utf-8', errors='ignore')).hexdigest()

                    messages.append({
                        'id': msg_id,
                        'sender': sender,
                        'subject': subject,
                        'body': body,
                        'received_at': received_at,
                        'detail_url': href,
                    })
                except Exception:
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
