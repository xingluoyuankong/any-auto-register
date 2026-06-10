"""Free SMS Scraper — 基于Web爬取的免费SMS验证服务

通过爬取免费接收SMS网站来获取验证码：
- smstome.com
- quackr.io
- receive-sms-free.cc
- anonymsms.com

警告：
- 这些服务是公共的，任何人都可以查看收到的短信
- 不适合敏感账户注册
- 网页结构可能变化，导致爬虫失效
- 仅供测试和教育用途

使用方法:
    from providers.sms.free_sms_scraper import FreeSmsScraperProvider
    
    provider = FreeSmsScraperProvider(site="smstome.com", country="usa")
    activation = provider.get_number(service="openai")
    print(f"手机号: {activation.phone_number}")
    
    code = provider.get_code(activation.activation_id, timeout=120)
    print(f"验证码: {code}")
"""
from __future__ import annotations

import random
import re
import time
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from core.base_sms import BaseSmsProvider, SmsActivation
from providers.registry import register_provider


class FreeSmsScraperProvider(BaseSmsProvider):
    """免费SMS Web爬取提供商
    
    支持的网站:
    - smstome.com
    - quackr.io (通过shelex API更好)
    """
    
    # 支持的网站配置
    SITES = {
        "smstome.com": {
            "base_url": "https://smstome.com",
            "countries": {
                "usa": "/country/usa/",
                "canada": "/country/canada/",
                "uk": "/country/uk/",
                "australia": "/country/australia/",
            },
            "number_selector": ".number-box",
            "message_selector": ".message-item",
        },
    }
    
    def __init__(
        self,
        site: str = "smstome.com",
        country: str = "usa",
        proxy: Optional[str] = None,
    ):
        """初始化 Web Scraper SMS 提供商
        
        Args:
            site: 网站名称，目前支持 smstome.com
            country: 国家代码（usa, canada, uk, australia）
            proxy: 可选的代理服务器
        """
        if site not in self.SITES:
            raise ValueError(f"不支持的网站: {site}，支持: {list(self.SITES.keys())}")
        
        self.site_name = site
        self.site_config = self.SITES[site]
        self.country = country.lower()
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0",
        })
        
        self._current_number: Optional[str] = None
        self._current_number_url: Optional[str] = None
    
    def _get_country_url(self) -> str:
        """获取国家页面URL"""
        country_path = self.site_config["countries"].get(
            self.country, 
            self.site_config["countries"].get("usa", "")
        )
        return urljoin(self.site_config["base_url"], country_path)
    
    def _fetch_numbers(self) -> list[dict]:
        """获取可用的电话号码列表"""
        url = self._get_country_url()
        try:
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            numbers = []
            
            # 查找号码元素
            number_boxes = soup.select(self.site_config.get("number_selector", ".number-box"))
            
            for box in number_boxes:
                try:
                    # 提取号码
                    number_elem = box.select_one(".number, .phone-number, h3, h4")
                    if not number_elem:
                        continue
                    
                    number_text = number_elem.get_text(strip=True)
                    # 清理号码（只保留数字和+）
                    phone_number = re.sub(r'[^\d+]', '', number_text)
                    
                    if not phone_number:
                        continue
                    
                    # 确保号码以+开头
                    if not phone_number.startswith("+"):
                        # 根据国家添加默认区号
                        country_codes = {
                            "usa": "+1",
                            "canada": "+1",
                            "uk": "+44",
                            "australia": "+61",
                        }
                        phone_number = country_codes.get(self.country, "+1") + phone_number
                    
                    # 获取号码详情页链接
                    link_elem = box.select_one("a[href]")
                    if link_elem:
                        href = link_elem.get("href", "")
                        number_url = urljoin(self.site_config["base_url"], href)
                    else:
                        number_url = url
                    
                    numbers.append({
                        "number": phone_number,
                        "url": number_url,
                        "country": self.country,
                    })
                    
                except Exception as e:
                    print(f"[FreeSmsScraper] 解析号码失败: {e}")
                    continue
            
            return numbers
            
        except Exception as e:
            raise RuntimeError(f"[FreeSmsScraper] 获取号码列表失败: {e}")
    
    def get_number(
        self,
        *,
        service: str,
        country: str = ""
    ) -> SmsActivation:
        """获取一个临时电话号码
        
        Args:
            service: 目标服务名称
            country: 可选的国家代码
            
        Returns:
            SmsActivation: 包含电话号码和激活信息的对象
        """
        if country:
            self.country = country.lower()
        
        # 获取号码列表
        numbers = self._fetch_numbers()
        if not numbers:
            raise RuntimeError(f"[FreeSmsScraper] 未找到可用的电话号码 (site={self.site_name}, country={self.country})")
        
        # 随机选择一个号码
        number_info = random.choice(numbers)
        self._current_number = number_info["number"]
        self._current_number_url = number_info["url"]
        
        # 创建激活ID
        activation_id = f"{self.site_name}:{self.country}:{self._current_number.replace('+', '')}"
        
        print(f"[FreeSmsScraper] 获取到临时号码: {self._current_number}")
        print(f"[FreeSmsScraper] ⚠️ 注意: 这是一个公共号码，任何人都可以看到接收到的短信")
        print(f"[FreeSmsScraper] 详情页: {self._current_number_url}")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=self._current_number,
            country=self.country,
            metadata={
                "site": self.site_name,
                "service": service,
                "number_url": self._current_number_url,
            },
        )
    
    def _fetch_messages(self, number_url: str) -> list[dict]:
        """获取指定号码的短信列表"""
        try:
            response = self._session.get(number_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            messages = []
            
            # 查找短信元素
            message_items = soup.select(self.site_config.get("message_selector", ".message-item"))
            
            for item in message_items:
                try:
                    # 提取发送者
                    sender_elem = item.select_one(".sender, .from, .sender-name")
                    sender = sender_elem.get_text(strip=True) if sender_elem else "Unknown"
                    
                    # 提取短信内容
                    content_elem = item.select_one(".message-content, .sms-text, .content, p")
                    content = content_elem.get_text(strip=True) if content_elem else ""
                    
                    # 提取时间
                    time_elem = item.select_one(".time, .timestamp, .date")
                    timestamp = time_elem.get_text(strip=True) if time_elem else ""
                    
                    if content:
                        messages.append({
                            "sender": sender,
                            "content": content,
                            "time": timestamp,
                        })
                        
                except Exception as e:
                    print(f"[FreeSmsScraper] 解析短信失败: {e}")
                    continue
            
            return messages
            
        except Exception as e:
            raise RuntimeError(f"[FreeSmsScraper] 获取短信列表失败: {e}")
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码
        
        Args:
            activation_id: 激活ID
            timeout: 超时时间（秒）
            
        Returns:
            str: 验证码
        """
        if not self._current_number_url:
            raise RuntimeError("[FreeSmsScraper] 未设置当前号码URL")
        
        # 服务关键词映射
        service_patterns = {
            "openai": [r'\d{6}', r'OpenAI', r'ChatGPT'],
            "chatgpt": [r'\d{6}', r'OpenAI', r'ChatGPT'],
            "google": [r'\d{6}', r'G-', r'Google'],
            "telegram": [r'\d{5}', r'Telegram'],
            "whatsapp": [r'\d{6}', r'WhatsApp', r'WA'],
            "facebook": [r'\d{6}', r'FB', r'Facebook'],
            "instagram": [r'\d{6}', r'Instagram', r'IG'],
            "twitter": [r'\d{6}', r'Twitter', r'X'],
            "amazon": [r'\d{6}', r'Amazon'],
            "microsoft": [r'\d{6}', r'Microsoft'],
            "default": [r'\d{4,8}'],
        }
        
        start_time = time.time()
        seen_messages = set()
        
        while time.time() - start_time < timeout:
            try:
                messages = self._fetch_messages(self._current_number_url)
                
                for msg in messages:
                    # 创建消息唯一标识
                    msg_id = f"{msg['sender']}:{msg['content'][:50]}"
                    if msg_id in seen_messages:
                        continue
                    seen_messages.add(msg_id)
                    
                    content = msg["content"]
                    sender = msg["sender"]
                    
                    # 尝试匹配验证码
                    # 优先匹配6位数字
                    patterns = [
                        r'(?<!\d)(\d{6})(?!\d)',  # 6位数字
                        r'code[\s:]+(\d{4,8})',  # code: 123456
                        r'OTP[\s:]+(\d{4,8})',  # OTP: 123456
                        r'验证码[\s:]+(\d{4,8})',  # 验证码: 123456
                        r'\b\d{4,8}\b',  # 4-8位数字
                    ]
                    
                    for pattern in patterns:
                        matches = re.findall(pattern, content, re.IGNORECASE)
                        if matches:
                            code = matches[0]
                            # 验证码通常是6位
                            if len(code) == 6:
                                print(f"[FreeSmsScraper] 从 {sender} 获取到验证码: {code}")
                                return code
                            elif len(code) >= 4:
                                print(f"[FreeSmsScraper] 从 {sender} 获取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[FreeSmsScraper] 查询短信失败: {e}")
            
            time.sleep(5)
        
        raise TimeoutError(f"[FreeSmsScraper] 等待验证码超时 ({timeout}s)")
    
    def cancel(self, activation_id: str) -> bool:
        """取消/释放号码（公共号码无需取消）"""
        print(f"[FreeSmsScraper] 号码已释放（公共号码）")
        return True
    
    def report_success(self, activation_id: str) -> bool:
        """报告成功（无实际作用）"""
        return True
    
    def set_resend_callback(self, callback) -> None:
        """不支持"""
        pass
    
    def mark_code_failed(self, activation_id: str, reason: str = "") -> None:
        """不支持"""
        pass
    
    def mark_send_failed(self, activation_id: str, reason: str = "") -> None:
        """不支持"""
        pass
    
    def mark_send_succeeded(self, activation_id: str) -> None:
        """不支持"""
        pass


# 注册到统一注册表
register_provider("sms", "free_sms_scraper_api")(FreeSmsScraperProvider)
