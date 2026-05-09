"""SMS24.me — 免费SMS接码服务

SMS24.me 是一个完全免费的SMS接码服务：
- 完全免费，无需注册
- 支持多个国家
- 实时更新号码
- 简单的Web界面

网站: https://sms24.me/en
API: 支持RESTful接口

使用示例:
    from providers.sms.sms24_me import Sms24MeProvider
    
    provider = Sms24MeProvider(country="us")
    activation = provider.get_number(service="github")
    print(f"手机号: {activation.phone_number}")
    
    code = provider.get_code(activation.activation_id, timeout=120)
    print(f"验证码: {code}")
"""
from __future__ import annotations

import re
import time
from typing import Optional

import requests
from bs4 import BeautifulSoup

from core.base_sms import BaseSmsProvider, SmsActivation
from providers.registry import register_provider


class Sms24MeProvider(BaseSmsProvider):
    """SMS24.me 免费SMS接码提供商"""
    
    BASE_URL = "https://sms24.me"
    
    # 支持的国家
    COUNTRIES = {
        "us": "en/countries/us",
        "uk": "en/countries/uk", 
        "canada": "en/countries/ca",
        "australia": "en/countries/au",
        "germany": "en/countries/de",
        "france": "en/countries/fr",
        "spain": "en/countries/es",
        "italy": "en/countries/it",
        "netherlands": "en/countries/nl",
        "poland": "en/countries/pl",
        "sweden": "en/countries/se",
        "norway": "en/countries/no",
        "denmark": "en/countries/dk",
        "finland": "en/countries/fi",
        "belgium": "en/countries/be",
    }
    
    def __init__(self, country: str = "us", proxy: Optional[str] = None):
        """初始化 SMS24.me 提供商
        
        Args:
            country: 国家代码 (us, uk, canada等)
            proxy: 可选的代理服务器
        """
        self.country = country.lower()
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        self._session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        })
    
    def _get_country_url(self) -> str:
        """获取国家页面URL"""
        country_path = self.COUNTRIES.get(self.country, self.COUNTRIES["us"])
        return f"{self.BASE_URL}/{country_path}"
    
    def _fetch_numbers(self) -> list[dict]:
        """获取可用的电话号码列表"""
        url = self._get_country_url()
        try:
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            numbers = []
            
            # 查找号码元素 - SMS24.me使用特定的HTML结构
            number_elements = soup.select(".number-row, .phone-item, .list-group-item, tr")
            
            for elem in number_elements:
                try:
                    # 提取号码
                    number_text = elem.get_text(strip=True)
                    # 清理号码，提取有效的电话号码格式
                    phone_match = re.search(r'(\+\d{10,15})', number_text)
                    if phone_match:
                        phone_number = phone_match.group(1)
                        
                        numbers.append({
                            "number": phone_number,
                            "country": self.country,
                        })
                        
                except Exception:
                    continue
            
            return numbers
            
        except Exception as e:
            raise RuntimeError(f"[Sms24Me] 获取号码列表失败: {e}")
    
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
            raise RuntimeError(f"[Sms24Me] 未找到可用的电话号码 (country={self.country})")
        
        number_info = numbers[0]  # 使用第一个可用号码
        phone_number = number_info["number"]
        
        activation_id = f"sms24_me:{self.country}:{service}:{phone_number.replace('+', '')}"
        
        print(f"[Sms24Me] 获取到临时号码: {phone_number}")
        print(f"[Sms24Me] ⚠️ 注意: 这是公共号码，任何人都可以看到短信")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=phone_number,
            country=self.country,
            metadata={
                "service": "sms24_me",
                "target_service": service,
            },
        )
    
    def _fetch_messages(self, phone: str) -> list[dict]:
        """获取指定号码的短信列表"""
        try:
            url = self._get_country_url()
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            messages = []
            
            # 查找短信元素
            message_items = soup.select(".message-row, .sms-item, .message-content")
            
            for item in message_items:
                try:
                    content = item.get_text(strip=True)
                    
                    # 检查是否包含我们的号码
                    if phone.replace('+', '') in content or phone in content:
                        # 提取发送者和内容
                        parts = content.split('\n')
                        if len(parts) >= 2:
                            sender = parts[0].strip()
                            msg_content = parts[1].strip()
                            
                            messages.append({
                                "sender": sender,
                                "content": msg_content,
                                "time": "",
                            })
                        
                except Exception:
                    continue
            
            return messages
            
        except Exception as e:
            raise RuntimeError(f"[Sms24Me] 获取短信列表失败: {e}")
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码"""
        parts = activation_id.split(":")
        if len(parts) < 4:
            raise RuntimeError(f"[Sms24Me] 无效的激活ID: {activation_id}")
        
        phone = f"+{parts[3]}"
        service = parts[2]
        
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
                                print(f"[Sms24Me] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                            elif len(code) >= 4:
                                print(f"[Sms24Me] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[Sms24Me] 查询短信失败: {e}")
            
            time.sleep(5)
        
        raise TimeoutError(f"[Sms24Me] 等待验证码超时 ({timeout}s)")
    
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
register_provider("sms", "sms24_me_api")(Sms24MeProvider)
