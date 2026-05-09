"""2Captcha.com — 免费验证码解决服务

2Captcha.com 是一个提供免费额度的验证码解决服务：
- 免费试用额度
- 支持多种验证码类型
- 响应速度快
- API简单易用

网站: https://2captcha.com
API文档: https://2captcha.com/2captcha-api

支持类型：
- reCAPTCHA v2/v3
- hCaptcha
- Turnstile
- FunCaptcha
- GeeTest
- 图片验证码

使用示例:
    from providers.captcha.two_captcha import TwoCaptcha
    
    captcha = TwoCaptcha(api_key="your-api-key")
    token = captcha.solve_turnstile(
        page_url="https://example.com/login",
        site_key="0x4AAAAAAA..."
    )
    print(f"解决结果: {token}")
"""
from core.base_captcha import BaseCaptcha
from providers.registry import register_provider
import requests
import time
from typing import Optional


@register_provider("captcha", "two_captcha_api")
class TwoCaptcha(BaseCaptcha):
    """2Captcha 验证码解决服务"""
    
    API_BASE = "https://2captcha.com"
    
    def __init__(self, api_key: str, proxy: Optional[str] = None):
        """初始化 2Captcha 服务
        
        Args:
            api_key: 2Captcha API Key (免费注册获取)
            proxy: 可选的代理服务器
        """
        self.api_key = api_key
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        
    @classmethod
    def from_config(cls, config: dict) -> 'TwoCaptcha':
        """从配置创建实例"""
        api_key = str(config.get("two_captcha_api_key", "") or "").strip()
        if not api_key:
            raise RuntimeError("2Captcha API Key 未配置")
        proxy = config.get("two_captcha_proxy") or config.get("proxy")
        return cls(api_key=api_key, proxy=proxy)
    
    def _make_request(self, method: str, data: dict) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{method}"
        
        try:
            response = requests.post(
                url,
                data={**data, "key": self.api_key},
                proxies=self.proxy,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"2Captcha API请求失败: {e}")
    
    def solve_turnstile(self, page_url: str, site_key: str) -> str:
        """解决 Turnstile 验证码"""
        data = {
            "method": "turnstile",
            "sitekey": site_key,
            "pageurl": page_url,
            "json": 1,
        }
        
        result = self._make_request("in.php", data)
        task_id = result.get("request")
        
        if result.get("status") != 1 or not task_id:
            raise RuntimeError(f"2Captcha 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(60):
            time.sleep(3)
            
            try:
                result = self._make_request("res.php", {
                    "action": "get",
                    "id": task_id,
                    "json": 1,
                })
                
                if result.get("status") == 1:
                    token = result.get("request")
                    if token:
                        return str(token)
                
                if result.get("request") == "CAPCHA_NOT_READY":
                    continue
                
                if result.get("request") == "ERROR_CAPTCHA_UNSOLVABLE":
                    raise RuntimeError(f"2Captcha 无法解决验证码")
                    
            except Exception as e:
                if "无法解决验证码" in str(e):
                    raise
        
        raise TimeoutError("2Captcha Turnstile 解决超时")
    
    def solve_image(self, image_b64: str) -> str:
        """解决图片验证码"""
        data = {
            "method": "base64",
            "body": image_b64,
            "json": 1,
        }
        
        result = self._make_request("in.php", data)
        task_id = result.get("request")
        
        if result.get("status") != 1 or not task_id:
            raise RuntimeError(f"2Captcha 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(30):
            time.sleep(2)
            
            try:
                result = self._make_request("res.php", {
                    "action": "get",
                    "id": task_id,
                    "json": 1,
                })
                
                if result.get("status") == 1:
                    text = result.get("request")
                    if text:
                        return str(text)
                
                if result.get("request") == "CAPCHA_NOT_READY":
                    continue
                
                if result.get("request") == "ERROR_CAPTCHA_UNSOLVABLE":
                    raise RuntimeError(f"2Captcha 无法解决验证码")
                    
            except Exception as e:
                if "无法解决验证码" in str(e):
                    raise
        
        raise TimeoutError("2Captcha Image 解决超时")
