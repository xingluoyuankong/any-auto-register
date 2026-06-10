"""SolveCaptcha — 免费验证码解决服务

SolveCaptcha 是一个提供免费额度的验证码解决服务：
- 支持多种验证码类型
- 免费试用额度
- API简单易用
- 响应速度快

网站: https://solvecaptcha.com
API文档: https://solvecaptcha.com/api

支持类型：
- reCAPTCHA v2/v3
- hCaptcha
- Turnstile
- FunCaptcha
- GeeTest
- 图片验证码

使用示例:
    from providers.captcha.solvecaptcha import SolveCaptcha
    
    captcha = SolveCaptcha(api_key="your-api-key")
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


@register_provider("captcha", "solvecaptcha_api")
class SolveCaptcha(BaseCaptcha):
    """SolveCaptcha 验证码解决服务"""
    
    API_BASE = "https://api.solvecaptcha.com"
    
    def __init__(self, api_key: str, proxy: Optional[str] = None):
        """初始化 SolveCaptcha 服务
        
        Args:
            api_key: SolveCaptcha API Key (免费注册获取)
            proxy: 可选的代理服务器
        """
        self.api_key = api_key
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        
    @classmethod
    def from_config(cls, config: dict) -> 'SolveCaptcha':
        """从配置创建实例"""
        api_key = str(config.get("solvecaptcha_api_key", "") or "").strip()
        if not api_key:
            raise RuntimeError("SolveCaptcha API Key 未配置")
        proxy = config.get("solvecaptcha_proxy") or config.get("proxy")
        return cls(api_key=api_key, proxy=proxy)
    
    def _make_request(self, endpoint: str, data: dict) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint}"
        headers = {
            "Content-Type": "application/json",
        }
        
        try:
            response = requests.post(
                url,
                headers=headers,
                json={**data, "clientKey": self.api_key},
                proxies=self.proxy,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"SolveCaptcha API请求失败: {e}")
    
    def solve_turnstile(self, page_url: str, site_key: str) -> str:
        """解决 Turnstile 验证码"""
        data = {
            "task": {
                "type": "TurnstileTaskProxyless",
                "websiteURL": page_url,
                "websiteKey": site_key,
            }
        }
        
        result = self._make_request("createTask", data)
        task_id = result.get("taskId")
        
        if not task_id:
            raise RuntimeError(f"SolveCaptcha 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(60):
            time.sleep(3)
            
            try:
                result = self._make_request("getTaskResult", {"taskId": task_id})
                
                if result.get("status") == "ready":
                    token = result.get("solution", {}).get("token")
                    if token:
                        return str(token)
                
                if result.get("status") == "failed" or result.get("errorId"):
                    raise RuntimeError(f"SolveCaptcha 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
        
        raise TimeoutError("SolveCaptcha Turnstile 解决超时")
    
    def solve_image(self, image_b64: str) -> str:
        """解决图片验证码"""
        data = {
            "task": {
                "type": "ImageToTextTask",
                "body": image_b64,
            }
        }
        
        result = self._make_request("createTask", data)
        task_id = result.get("taskId")
        
        if not task_id:
            raise RuntimeError(f"SolveCaptcha 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(30):
            time.sleep(2)
            
            try:
                result = self._make_request("getTaskResult", {"taskId": task_id})
                
                if result.get("status") == "ready":
                    text = result.get("solution", {}).get("text")
                    if text:
                        return str(text)
                
                if result.get("status") == "failed" or result.get("errorId"):
                    raise RuntimeError(f"SolveCaptcha 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
        
        raise TimeoutError("SolveCaptcha Image 解决超时")
