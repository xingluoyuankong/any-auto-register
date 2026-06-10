"""Free OTP API — 免费OTP接码服务

Free OTP API 是一个完全免费的OTP接码服务：
- 完全免费，无需API Key
- 支持多个国家
- 实时获取OTP
- 基于GitHub开源项目

网站: https://otp-api.shelex.dev/
GitHub: https://github.com/Shelex/free-otp-api

使用示例:
    from providers.sms.free_otp_api import FreeOtpApiProvider
    
    provider = FreeOtpApiProvider(country="USA")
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

from core.base_sms import BaseSmsProvider, SmsActivation
from providers.registry import register_provider


class FreeOtpApiProvider(BaseSmsProvider):
    """Free OTP API 免费OTP接码提供商"""
    
    API_BASE = "https://otp-api.shelex.dev/api"
    
    # 支持的国家
    COUNTRIES = {
        "usa": "USA",
        "uk": "UK", 
        "canada": "Canada",
        "ukraine": "Ukraine",
        "moldova": "Moldova",
        "germany": "Germany",
        "france": "France",
        "spain": "Spain",
        "italy": "Italy",
        "netherlands": "Netherlands",
        "poland": "Poland",
        "sweden": "Sweden",
        "norway": "Norway",
        "denmark": "Denmark",
        "finland": "Finland",
        "belgium": "Belgium",
        "australia": "Australia",
        "ireland": "Ireland",
        "austria": "Austria",
        "switzerland": "Switzerland",
    }
    
    def __init__(self, country: str = "usa", proxy: Optional[str] = None):
        """初始化 Free OTP API 提供商
        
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
            "Accept": "application/json",
            "Content-Type": "application/json",
        })
    
    def _get_country_name(self) -> str:
        """获取国家名称"""
        return self.COUNTRIES.get(self.country, self.COUNTRIES["usa"])
    
    def _make_request(self, endpoint: str, params: dict = None) -> dict:
        """发送API请求"""
        try:
            url = f"{self.API_BASE}/{endpoint}"
            response = self._session.get(
                url,
                params=params or {},
                timeout=15
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"[FreeOtpApi] API请求失败: {e}")
    
    def _fetch_numbers(self) -> list[dict]:
        """获取可用的电话号码列表"""
        try:
            country_name = self._get_country_name()
            result = self._make_request("numbers", {"country": country_name})
            
            if isinstance(result, dict) and "numbers" in result:
                numbers = []
                for number in result["numbers"]:
                    if isinstance(number, str) and number.startswith('+'):
                        numbers.append({
                            "number": number,
                            "country": self.country,
                        })
                return numbers
            elif isinstance(result, list):
                numbers = []
                for number in result:
                    if isinstance(number, str) and number.startswith('+'):
                        numbers.append({
                            "number": number,
                            "country": self.country,
                        })
                return numbers
            
            return []
            
        except Exception as e:
            raise RuntimeError(f"[FreeOtpApi] 获取号码列表失败: {e}")
    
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
            raise RuntimeError(f"[FreeOtpApi] 未找到可用的电话号码 (country={self.country})")
        
        number_info = numbers[0]  # 使用第一个可用号码
        phone_number = number_info["number"]
        
        activation_id = f"free_otp_api:{self.country}:{service}:{phone_number.replace('+', '')}"
        
        print(f"[FreeOtpApi] 获取到临时号码: {phone_number}")
        print(f"[FreeOtpApi] ⚠️ 注意: 这是公共号码，任何人都可以看到短信")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=phone_number,
            country=self.country,
            metadata={
                "service": "free_otp_api",
                "target_service": service,
            },
        )
    
    def _fetch_messages(self, phone: str, match: str = None, ago: str = "30s") -> list[dict]:
        """获取指定号码的短信列表"""
        try:
            params = {
                "number": phone,
                "ago": ago
            }
            if match:
                params["match"] = match
            
            result = self._make_request("sms", params)
            
            if isinstance(result, dict) and "sms" in result:
                return result["sms"]
            elif isinstance(result, list):
                return result
            
            return []
            
        except Exception as e:
            raise RuntimeError(f"[FreeOtpApi] 获取短信列表失败: {e}")
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码"""
        parts = activation_id.split(":")
        if len(parts) < 4:
            raise RuntimeError(f"[FreeOtpApi] 无效的激活ID: {activation_id}")
        
        phone = f"+{parts[3]}"
        service = parts[2]
        
        start_time = time.time()
        seen_messages = set()
        
        while time.time() - start_time < timeout:
            try:
                # 使用服务名称作为匹配关键词
                messages = self._fetch_messages(phone, match=service, ago="30s")
                
                for msg in messages:
                    if isinstance(msg, dict):
                        content = msg.get("content", msg.get("message", ""))
                        msg_id = f"{content[:50]}"
                    elif isinstance(msg, str):
                        content = msg
                        msg_id = f"{content[:50]}"
                    else:
                        continue
                    
                    if msg_id in seen_messages:
                        continue
                    seen_messages.add(msg_id)
                    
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
                                print(f"[FreeOtpApi] 获取到验证码: {code}")
                                return code
                            elif len(code) >= 4:
                                print(f"[FreeOtpApi] 获取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[FreeOtpApi] 查询短信失败: {e}")
            
            time.sleep(3)
        
        raise TimeoutError(f"[FreeOtpApi] 等待验证码超时 ({timeout}s)")
    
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
register_provider("sms", "free_otp_api_new")(FreeOtpApiProvider)
