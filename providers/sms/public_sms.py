"""Public SMS — 基于公共SMS网站的免费接码服务

使用公开的免费SMS网站进行接码：
- 7sim.org
- receivesms.org
- sms-receive.net
- receive-smss.com

特点：
- 完全免费，无需API Key
- 使用公共号码
- 通过网页爬取获取短信
- 适合测试用途

使用示例:
    from providers.sms.public_sms import PublicSmsProvider
    
    provider = PublicSmsProvider(service="7sim", country="usa")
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
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from core.base_sms import BaseSmsProvider, SmsActivation
from providers.registry import register_provider


class PublicSmsProvider(BaseSmsProvider):
    """公共SMS网站接码提供商
    
    支持的网站:
    - 7sim.org
    - receivesms.org
    - sms-receive.net
    - receive-smss.com
    """
    
    SERVICES = {
        "7sim": {
            "base_url": "https://7sim.org",
            "countries": {
                "usa": "/free-phone-number-usa",
                "uk": "/free-phone-number-uk",
                "canada": "/free-phone-number-canada",
            },
        },
        "receivesms": {
            "base_url": "https://receivesms.org",
            "countries": {
                "usa": "/usa-phone-number",
                "uk": "/uk-phone-number",
                "canada": "/canada-phone-number",
            },
        },
    }
    
    def __init__(
        self,
        service: str = "7sim",
        country: str = "usa",
        proxy: Optional[str] = None,
    ):
        """初始化公共SMS提供商
        
        Args:
            service: 服务名称 (7sim, receivesms)
            country: 国家代码 (usa, uk, canada)
            proxy: 可选的代理服务器
        """
        if service not in self.SERVICES:
            service = "7sim"
        
        self.service_name = service
        self.service_config = self.SERVICES[service]
        self.base_url = self.service_config["base_url"]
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
    
    def _get_country_url(self) -> str:
        """获取国家页面URL"""
        country_path = self.service_config["countries"].get(
            self.country,
            self.service_config["countries"].get("usa", "")
        )
        return urljoin(self.base_url, country_path)
    
    def _fetch_numbers(self) -> list[dict]:
        """获取可用的电话号码列表"""
        url = self._get_country_url()
        try:
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            numbers = []
            
            # 查找号码元素
            number_elements = soup.select(".number-item, .phone-number, .list-number, tr")
            
            for elem in number_elements:
                try:
                    # 提取号码
                    number_text = elem.get_text(strip=True)
                    # 清理号码
                    phone_number = re.sub(r'[^\d+]', '', number_text)
                    
                    if phone_number and len(phone_number) >= 10:
                        if not phone_number.startswith("+"):
                            phone_number = f"+{phone_number}"
                        
                        numbers.append({
                            "number": phone_number,
                            "country": self.country,
                        })
                        
                except Exception:
                    continue
            
            return numbers
            
        except Exception as e:
            raise RuntimeError(f"[PublicSMS] 获取号码列表失败: {e}")
    
    def get_number(
        self,
        *,
        service: str,
        country: str = ""
    ) -> SmsActivation:
        """获取一个临时电话号码"""
        if country:
            self.country = country.lower()
        
        numbers = self._fetch_numbers()
        if not numbers:
            raise RuntimeError(f"[PublicSMS] 未找到可用的电话号码 (service={self.service_name}, country={self.country})")
        
        number_info = random.choice(numbers)
        phone_number = number_info["number"]
        
        activation_id = f"{self.service_name}:{self.country}:{phone_number.replace('+', '')}"
        
        print(f"[PublicSMS] 获取到临时号码: {phone_number}")
        print(f"[PublicSMS] ⚠️ 注意: 这是公共号码，任何人都可以看到短信")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=phone_number,
            country=self.country,
            metadata={
                "service": self.service_name,
                "target_service": service,
            },
        )
    
    def _fetch_messages(self, phone: str) -> list[dict]:
        """获取指定号码的短信列表"""
        try:
            # 构建短信详情页URL
            url = f"{self.base_url}/sms/{phone.replace('+', '')}"
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            messages = []
            
            # 查找短信元素
            message_items = soup.select(".message-item, .sms-item, tr")
            
            for item in message_items:
                try:
                    sender = item.select_one(".sender, .from").get_text(strip=True) if item.select_one(".sender, .from") else "Unknown"
                    content = item.select_one(".message-content, .sms-text, .content").get_text(strip=True) if item.select_one(".message-content, .sms-text, .content") else ""
                    time_text = item.select_one(".time, .timestamp").get_text(strip=True) if item.select_one(".time, .timestamp") else ""
                    
                    if content:
                        messages.append({
                            "sender": sender,
                            "content": content,
                            "time": time_text,
                        })
                        
                except Exception:
                    continue
            
            return messages
            
        except Exception as e:
            raise RuntimeError(f"[PublicSMS] 获取短信列表失败: {e}")
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码"""
        parts = activation_id.split(":")
        phone = f"+{parts[2]}" if len(parts) > 2 else ""
        
        if not phone:
            raise RuntimeError(f"[PublicSMS] 无效的激活ID: {activation_id}")
        
        start_time = time.time()
        seen_messages = set()
        
        while time.time() - start_time < timeout:
            try:
                messages = self._fetch_messages(phone)
                
                for msg in messages:
                    msg_id = f"{msg['sender']}:{msg['content'][:50]}"
                    if msg_id in seen_messages:
                        continue
                    seen_messages.add(msg_id)
                    
                    content = msg["content"]
                    
                    # 匹配验证码
                    patterns = [
                        r'(?<!#)(?<!\d)(\d{6})(?!\d)',
                        r'code[\s:]+(\d{4,8})',
                        r'OTP[\s:]+(\d{4,8})',
                        r'验证码[\s:]+(\d{4,8})',
                        r'\b\d{4,8}\b',
                    ]
                    
                    for pattern in patterns:
                        matches = re.findall(pattern, content, re.IGNORECASE)
                        if matches:
                            code = matches[0]
                            if len(code) == 6:
                                print(f"[PublicSMS] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                            elif len(code) >= 4:
                                print(f"[PublicSMS] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[PublicSMS] 查询短信失败: {e}")
            
            time.sleep(5)
        
        raise TimeoutError(f"[PublicSMS] 等待验证码超时 ({timeout}s)")
    
    def cancel(self, activation_id: str) -> bool:
        """取消/释放号码（公共号码无需取消）"""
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
register_provider("sms", "public_sms_api")(PublicSmsProvider)
