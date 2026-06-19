"""
临时邮箱辅助模块 - 支持多个邮箱服务
"""
import time
import re
import requests
import random
import string
from typing import Optional


class GuerrillaEmailHelper:
    """基于 Guerrilla Mail 的临时邮箱 - 域名通过率更高"""
    
    BASE_URL = "https://api.guerrillamail.com/ajax.php"
    
    def __init__(self, proxy: str = None):
        self.proxy = {"http": proxy, "https": proxy} if proxy else None
        self._session = requests.Session()
        self._email = None
        self._sid_token = None
    
    def create_email(self) -> str:
        """创建临时邮箱"""
        r = self._session.get(self.BASE_URL, params={"f": "get_email_address"}, 
                             proxies=self.proxy, timeout=15)
        data = r.json()
        self._email = data.get("email_addr", "")
        self._sid_token = data.get("sid_token", "")
        print(f"[邮箱] 已创建 Guerrilla 邮箱: {self._email}")
        return self._email
    
    def wait_for_code(self, timeout: int = 120, keyword: str = "") -> Optional[str]:
        """等待验证码"""
        if not self._sid_token:
            raise RuntimeError("请先调用 create_email()")
        
        deadline = time.time() + timeout
        last_count = 0
        
        while time.time() < deadline:
            try:
                r = self._session.get(self.BASE_URL, params={
                    "f": "fetch_email",
                    "sid_token": self._sid_token,
                }, proxies=self.proxy, timeout=10)
                data = r.json()
                messages = data.get("list", [])
                
                if len(messages) > last_count:
                    last_count = len(messages)
                    latest = messages[0]
                    subject = latest.get("mail_subject", "")
                    body = latest.get("mail_body", "") or latest.get("mail_excerpt", "")
                    full = f"{subject} {body}"
                    
                    codes = re.findall(r'\b(\d{6})\b', full)
                    if codes:
                        code = codes[0]
                        print(f"[邮箱] 收到验证码: {code}")
                        return code
                    
                    codes = re.findall(r'\b(\d{4,8})\b', full)
                    if codes:
                        code = codes[0]
                        print(f"[邮箱] 收到验证码: {code}")
                        return code
                    
                    print(f"[邮箱] 收到邮件: {subject[:60]}")
                
            except Exception as e:
                print(f"[邮箱] 检查邮件失败: {e}")
            
            time.sleep(3)
        
        return None


# 默认使用 Guerrilla Mail
TempEmailHelper = GuerrillaEmailHelper
