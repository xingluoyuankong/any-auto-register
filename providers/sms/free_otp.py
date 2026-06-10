"""Shelex Free OTP API — 免费SMS验证服务

基于 https://otp-api.shelex.dev 的免费接码API，聚合多个免费SMS服务：
- receive-sms-free.cc
- anonymsms.com
- quackr.io
- smstome.com
- receivesms.co
- receiveasmsonline.com
- receive-smss-online.com

特点：
- 完全免费，无需API Key
- 使用公共临时电话号码
- 通过关键词匹配获取验证码
- 适合测试和低频次使用

使用限制：
- 这些号码是公开的，任何人都可以看到收到的短信
- 不适合敏感账户注册
- 号码可能被多个用户同时使用

使用方法:
    from providers.sms.free_otp import FreeOtpProvider
    
    provider = FreeOtpProvider(country="USA", source="quackr.io")
    activation = provider.get_number(service="openai")
    print(f"手机号: {activation.phone_number}")
    
    # 等待验证码
    code = provider.get_code(activation.activation_id, timeout=120)
    print(f"验证码: {code}")
"""
from __future__ import annotations

import random
import time
from typing import Optional

import requests

from core.base_sms import BaseSmsProvider, SmsActivation
from providers.registry import register_provider


class FreeOtpProvider(BaseSmsProvider):
    """Shelex Free OTP API 免费SMS验证服务
    
    API文档: https://github.com/Shelex/free-otp-api
    API Base URL: https://otp-api.shelex.dev/api/
    """
    
    API_BASE = "https://otp-api.shelex.dev/api"
    
    # 支持的数据源（免费SMS服务）
    SOURCES = [
        "quackr.io",
        "receive-sms-free.cc",
        "anonymsms.com",
        "smstome.com",
        "receivesms.co",
        "receiveasmsonline.com",
        "receive-smss-online.com",
    ]
    
    # 支持的国家
    DEFAULT_COUNTRIES = [
        "USA", "UK", "Canada", "Australia", "Germany",
        "France", "Spain", "Netherlands", "Sweden",
        "Ukraine", "Russia", "Poland", "Romania",
        "India", "China", "Japan", "Korea",
    ]
    
    def __init__(
        self,
        country: str = "USA",
        source: str = "quackr.io",
        proxy: Optional[str] = None,
        verify_ssl: bool = False,
    ):
        """初始化 Free OTP 提供商
        
        Args:
            country: 国家名称（如 USA, UK, Canada）
            source: 数据源，可选 quackr.io, receive-sms-free.cc 等
            proxy: 可选的代理服务器
            verify_ssl: 是否验证SSL证书（默认False，因为该API证书有问题）
        """
        self.default_country = country
        self.source = source if source in self.SOURCES else random.choice(self.SOURCES)
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = requests.Session()
        if self.proxy:
            self._session.proxies.update(self.proxy)
        self._session.verify = verify_ssl
        # 禁用SSL警告
        import urllib3
        urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    def _make_request(self, endpoint: str, params: Optional[dict] = None) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint.lstrip('/')}"
        try:
            response = self._session.get(url, params=params, timeout=20, verify=self._session.verify)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"Free OTP API请求失败: {e}")
    
    def get_countries(self) -> list[str]:
        """获取可用的国家列表"""
        try:
            result = self._make_request("/countries")
            if isinstance(result, list):
                return result
        except Exception as e:
            print(f"[FreeOTP] 获取国家列表失败: {e}")
        return self.DEFAULT_COUNTRIES
    
    def _get_phone_numbers(self, country: str) -> list[dict]:
        """获取指定国家的可用电话号码列表"""
        try:
            result = self._make_request(f"/list/{country}")
            if isinstance(result, list):
                return result
            elif isinstance(result, dict) and "numbers" in result:
                return result["numbers"]
        except Exception as e:
            print(f"[FreeOTP] 获取号码列表失败: {e}")
        return []
    
    def get_number(
        self,
        *,
        service: str,
        country: str = ""
    ) -> SmsActivation:
        """获取一个临时电话号码
        
        Args:
            service: 目标服务（如 openai, google, telegram）
            country: 可选的国家，默认使用初始化时设置的国家
            
        Returns:
            SmsActivation: 包含电话号码和激活ID的对象
        """
        target_country = country or self.default_country
        
        # 获取号码列表
        numbers = self._get_phone_numbers(target_country)
        if not numbers:
            # 尝试其他国家
            for c in self.DEFAULT_COUNTRIES:
                if c == target_country:
                    continue
                numbers = self._get_phone_numbers(c)
                if numbers:
                    target_country = c
                    break
        
        if not numbers:
            raise RuntimeError(f"[FreeOTP] 未找到可用的电话号码 (country={target_country})")
        
        # 随机选择一个号码
        number_info = random.choice(numbers)
        phone_number = str(number_info.get("number") or number_info.get("phone", ""))
        
        if not phone_number:
            raise RuntimeError("[FreeOTP] 返回的电话号码为空")
        
        # 格式化电话号码（添加+号）
        if not phone_number.startswith("+"):
            phone_number = f"+{phone_number}"
        
        # 创建激活ID（格式：country:phone:source）
        activation_id = f"{target_country}:{phone_number.replace('+', '')}:{self.source}"
        
        print(f"[FreeOTP] 获取到临时号码: {phone_number} (国家: {target_country}, 来源: {self.source})")
        print(f"[FreeOTP] ⚠️ 注意: 这是一个公共号码，任何人都可以看到接收到的短信")
        
        return SmsActivation(
            activation_id=activation_id,
            phone_number=phone_number,
            country=target_country,
            metadata={
                "source": self.source,
                "service": service,
                "number_info": number_info,
            },
        )
    
    def get_code(
        self,
        activation_id: str,
        *,
        timeout: int = 120
    ) -> str:
        """等待并获取SMS验证码
        
        Args:
            activation_id: 激活ID（格式：country:phone:source）
            timeout: 超时时间（秒）
            
        Returns:
            str: 验证码
            
        Raises:
            TimeoutError: 超时未收到验证码
        """
        # 解析激活ID
        try:
            parts = activation_id.split(":")
            country = parts[0]
            phone = parts[1]
            source = parts[2] if len(parts) > 2 else self.source
        except (IndexError, ValueError):
            raise RuntimeError(f"[FreeOTP] 无效的激活ID格式: {activation_id}")
        
        # 服务关键词映射
        service_keywords = {
            "openai": "OpenAI",
            "chatgpt": "OpenAI",
            "google": "Google",
            "telegram": "Telegram",
            "whatsapp": "WhatsApp",
            "facebook": "Facebook",
            "instagram": "Instagram",
            "twitter": "Twitter",
            "amazon": "Amazon",
            "microsoft": "Microsoft",
            "apple": "Apple",
            "discord": "Discord",
            "tiktok": "TikTok",
            "snapchat": "Snapchat",
            "default": "code",
        }
        
        # 从metadata中提取服务信息
        match_keyword = service_keywords.get("default", "code")
        
        start_time = time.time()
        check_count = 0
        
        while time.time() - start_time < timeout:
            check_count += 1
            try:
                # 查询最新的短信
                params = {
                    "match": match_keyword,
                    "ago": f"{min(30 + check_count * 5, 120)}s",  # 动态调整查询时间范围
                    "source": source,
                }
                
                result = self._make_request(f"/{country}/{phone}", params=params)
                
                # 解析结果
                if isinstance(result, dict):
                    sms_text = result.get("sms") or result.get("text") or result.get("message", "")
                    otp_code = result.get("otp") or result.get("code")
                    
                    if otp_code:
                        print(f"[FreeOTP] 获取到验证码: {otp_code}")
                        return str(otp_code)
                    
                    # 如果没有提取到OTP，尝试从短信文本中解析
                    if sms_text:
                        import re
                        # 尝试匹配常见的验证码格式
                        patterns = [
                            r'\b\d{4,8}\b',  # 4-8位数字
                            r'code[\s:]+(\d+)',  # code: 123456
                            r'验证码[\s:]+(\d+)',  # 验证码: 123456
                            r'OTP[\s:]+(\d+)',  # OTP: 123456
                        ]
                        for pattern in patterns:
                            m = re.search(pattern, str(sms_text), re.IGNORECASE)
                            if m:
                                code = m.group(1) if m.groups() else m.group(0)
                                print(f"[FreeOTP] 从短信中提取到验证码: {code}")
                                return code
                
            except Exception as e:
                print(f"[FreeOTP] 查询验证码失败: {e}")
            
            time.sleep(5)
        
        raise TimeoutError(f"[FreeOTP] 等待验证码超时 ({timeout}s)")
    
    def cancel(self, activation_id: str) -> bool:
        """取消/释放号码
        
        对于公共号码服务，实际上没有"取消"的概念，
        因为号码是公开共享的。此方法仅作兼容性实现。
        
        Args:
            activation_id: 激活ID
            
        Returns:
            bool: 始终返回True
        """
        print(f"[FreeOTP] 号码已释放（公共号码，无需实际取消）")
        return True
    
    def report_success(self, activation_id: str) -> bool:
        """报告验证码使用成功
        
        对于免费服务，此操作无实际意义，仅作兼容性实现。
        
        Args:
            activation_id: 激活ID
            
        Returns:
            bool: 始终返回True
        """
        return True
    
    def set_resend_callback(self, callback) -> None:
        """设置重新发送回调（不支持）"""
        pass
    
    def mark_code_failed(self, activation_id: str, reason: str = "") -> None:
        """标记验证码失败（不支持）"""
        pass
    
    def mark_send_failed(self, activation_id: str, reason: str = "") -> None:
        """标记发送失败（不支持）"""
        pass
    
    def mark_send_succeeded(self, activation_id: str) -> None:
        """标记发送成功（不支持）"""
        pass


# 注册到统一注册表
register_provider("sms", "free_otp_api")(FreeOtpProvider)
