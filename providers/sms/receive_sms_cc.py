"""Receive-SMS.cc — 免费SMS接码服务

Receive-SMS.cc 是一个完全免费的SMS接码服务：
- 完全免费，无需注册
- 支持多个国家
- 无需API Key
- 简单的Web界面

网站: https://receive-sms.cc
支持的服务: GitHub, Telegram, WhatsApp等

使用示例:
    from providers.sms.receive_sms_cc import ReceiveSmsCcProvider
    
    provider = ReceiveSmsCcProvider(country="usa")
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


class ReceiveSmsCcProvider(BaseSmsProvider):
    """Receive-SMS.cc 免费SMS接码提供商"""
    
    BASE_URL = "https://receive-sms.cc"
    
    # 支持的国家
    COUNTRIES = {
        "usa": "united-states",
        "uk": "united-kingdom",
        "canada": "canada",
        "australia": "australia",
        "germany": "germany",
        "france": "france",
        "spain": "spain",
        "italy": "italy",
        "netherlands": "netherlands",
        "sweden": "sweden",
        "norway": "norway",
        "denmark": "denmark",
    }
    
    def __init__(self, country: str = "usa", proxy: Optional[str] = None):
        """初始化 Receive-SMS.cc 提供商
        
        Args:
            country: 国家代码 (usa, uk, canada等)
            proxy: 可选的代理服务器
        """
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
        country_path = self.COUNTRIES.get(self.country, self.COUNTRIES["usa"])
        return f"{self.BASE_URL}/{country_path}"
    
    def _fetch_numbers(self) -> list[dict]:
        """获取可用的电话号码列表"""
        url = self._get_country_url()
        try:
            response = self._session.get(url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            numbers = []
            
            # 查找号码元素
            number_elements = soup.select(".number-row, .phone-number, .list-group-item, tr, .number-item")
            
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
            raise RuntimeError(f"[ReceiveSmsCc] 获取号码列表失败: {e}")
    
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
            raise RuntimeError(f"[ReceiveSmsCc] 未找到可用的电话号码 (country={self.country})")
        
        number_info = numbers[0]  # 使用第一个可用号码
        phone_number = number_info["number"]
        
        activation_id = f"receive_sms_cc:{self.country}:{service}:{phone_number.replace('+', '')}"
        
        print(f"[ReceiveSmsCc] 获取到临时号码: {phone_number}")
        print(f"[ReceiveSmsCc] ⚠️ 注意: 这是公共号码，任何人都可以看到短信")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=phone_number,
            country=self.country,
            metadata={
                "service": "receive_sms_cc",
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
            message_items = soup.select(".message-row, .sms-item, .list-group-item, .message-content")
            
            for item in message_items:
                try:
                    content = item.get_text(strip=True)
                    
                    # 检查是否包含我们的号码
                    if phone.replace('+', '') in content:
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
            raise RuntimeError(f"[ReceiveSmsCc] 获取短信列表失败: {e}")
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码"""
        parts = activation_id.split(":")
        if len(parts) < 4:
            raise RuntimeError(f"[ReceiveSmsCc] 无效的激活ID: {activation_id}")
        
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
                                print(f"[ReceiveSmsCc] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                            elif len(code) >= 4:
                                print(f"[ReceiveSmsCc] 从 {msg['sender']} 获取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[ReceiveSmsCc] 查询短信失败: {e}")
            
            time.sleep(5)
        
        raise TimeoutError(f"[ReceiveSmsCc] 等待验证码超时 ({timeout}s)")
    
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
register_provider("sms", "receive_sms_cc_api")(ReceiveSmsCcProvider)
