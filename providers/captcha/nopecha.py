"""NopeCHA — 免费AI验证码解决服务

NopeCHA 是一个免费的AI驱动的验证码解决服务：
- 免费额度可用
- 支持多种验证码类型 (reCAPTCHA, hCaptcha, Turnstile, etc.)
- AI驱动，速度快
- 提供API和浏览器扩展

网站: https://nopecha.com
API文档: https://docs.nopecha.com/

特点：
- 免费额度：每日免费解决次数
- 支持类型：reCAPTCHA v2/v3, hCaptcha, Turnstile, FunCaptcha, AWS Captcha
- 响应速度：通常2-10秒

使用示例:
    from providers.captcha.nopecha import NopeCHA
    
    captcha = NopeCHA(api_key="your-api-key")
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


@register_provider("captcha", "nopecha_api")
class NopeCHA(BaseCaptcha):
    """NopeCHA AI验证码解决服务"""
    
    API_BASE = "https://api.nopecha.com"
    
    def __init__(self, api_key: str, proxy: Optional[str] = None):
        """初始化 NopeCHA 服务
        
        Args:
            api_key: NopeCHA API Key (免费注册获取)
            proxy: 可选的代理服务器
        """
        self.api_key = api_key
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        
    @classmethod
    def from_config(cls, config: dict) -> 'NopeCHA':
        """从配置创建实例"""
        api_key = str(config.get("nopecha_api_key", "") or "").strip()
        if not api_key:
            raise RuntimeError("NopeCHA API Key 未配置")
        proxy = config.get("nopecha_proxy") or config.get("proxy")
        return cls(api_key=api_key, proxy=proxy)
    
    def _make_request(self, endpoint: str, data: dict) -> dict:
        """发送API请求"""
        url = f"{self.API_BASE}/{endpoint}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        try:
            response = requests.post(
                url,
                headers=headers,
                json=data,
                proxies=self.proxy,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            raise RuntimeError(f"NopeCHA API请求失败: {e}")
    
    def solve_turnstile(self, page_url: str, site_key: str) -> str:
        """解决 Turnstile 验证码
        
        Args:
            page_url: 页面URL
            site_key: Turnstile site key
            
        Returns:
            str: 解决后的token
        """
        # 提交任务
        data = {
            "type": "Turnstile",
            "url": page_url,
            "sitekey": site_key,
        }
        
        result = self._make_request("solve", data)
        task_id = result.get("id") or result.get("task_id")
        
        if not task_id:
            raise RuntimeError(f"NopeCHA 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(60):  # 最多等待3分钟
            time.sleep(3)
            
            try:
                result = self._make_request(f"status/{task_id}", {})
                
                if result.get("status") == "completed":
                    token = result.get("solution") or result.get("token") or result.get("response")
                    if token:
                        return str(token)
                
                if result.get("status") == "failed" or result.get("error"):
                    raise RuntimeError(f"NopeCHA 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
                print(f"[NopeCHA] 轮询状态: {e}")
        
        raise TimeoutError("NopeCHA Turnstile 解决超时")
    
    def solve_recaptcha_v2(self, page_url: str, site_key: str, invisible: bool = False) -> str:
        """解决 reCAPTCHA v2
        
        Args:
            page_url: 页面URL
            site_key: reCAPTCHA site key
            invisible: 是否是不可见的reCAPTCHA
            
        Returns:
            str: 解决后的token
        """
        data = {
            "type": "ReCaptchaV2",
            "url": page_url,
            "sitekey": site_key,
            "invisible": invisible,
        }
        
        result = self._make_request("solve", data)
        task_id = result.get("id") or result.get("task_id")
        
        if not task_id:
            raise RuntimeError(f"NopeCHA 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(60):
            time.sleep(3)
            
            try:
                result = self._make_request(f"status/{task_id}", {})
                
                if result.get("status") == "completed":
                    token = result.get("solution") or result.get("token") or result.get("g_recaptcha_response")
                    if token:
                        return str(token)
                
                if result.get("status") == "failed" or result.get("error"):
                    raise RuntimeError(f"NopeCHA 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
        
        raise TimeoutError("NopeCHA reCAPTCHA 解决超时")
    
    def solve_hcaptcha(self, page_url: str, site_key: str) -> str:
        """解决 hCaptcha
        
        Args:
            page_url: 页面URL
            site_key: hCaptcha site key
            
        Returns:
            str: 解决后的token
        """
        data = {
            "type": "HCaptcha",
            "url": page_url,
            "sitekey": site_key,
        }
        
        result = self._make_request("solve", data)
        task_id = result.get("id") or result.get("task_id")
        
        if not task_id:
            raise RuntimeError(f"NopeCHA 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(60):
            time.sleep(3)
            
            try:
                result = self._make_request(f"status/{task_id}", {})
                
                if result.get("status") == "completed":
                    token = result.get("solution") or result.get("token") or result.get("h_captcha_response")
                    if token:
                        return str(token)
                
                if result.get("status") == "failed" or result.get("error"):
                    raise RuntimeError(f"NopeCHA 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
        
        raise TimeoutError("NopeCHA hCaptcha 解决超时")
    
    def solve_image(self, image_b64: str) -> str:
        """解决图片验证码
        
        Args:
            image_b64: Base64编码的图片
            
        Returns:
            str: 识别结果
        """
        data = {
            "type": "ImageCaptcha",
            "image": image_b64,
        }
        
        result = self._make_request("solve", data)
        task_id = result.get("id") or result.get("task_id")
        
        if not task_id:
            raise RuntimeError(f"NopeCHA 创建任务失败: {result}")
        
        # 轮询结果
        for _ in range(30):
            time.sleep(2)
            
            try:
                result = self._make_request(f"status/{task_id}", {})
                
                if result.get("status") == "completed":
                    text = result.get("solution") or result.get("text") or result.get("answer")
                    if text:
                        return str(text)
                
                if result.get("status") == "failed" or result.get("error"):
                    raise RuntimeError(f"NopeCHA 解决失败: {result}")
                    
            except Exception as e:
                if "解决失败" in str(e):
                    raise
        
        raise TimeoutError("NopeCHA Image 解决超时")
