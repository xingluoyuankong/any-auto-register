#!/usr/bin/env python3
"""
实际跑通 Grok (x.ai) 协议注册流程
获取可用的 sso cookie
"""
import sys
import time
import re
from typing import Optional

sys.path.insert(0, r"E:\API获取工具\auto-register-tools\any-auto-register")

class MailTm:
    """Mail.tm 临时邮箱服务"""
    def __init__(self, proxy: Optional[str] = None):
        import requests
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json"
        })
        if proxy:
            self.s.proxies = {"http": proxy, "https": proxy}
        self.email: Optional[str] = None
        self.password: Optional[str] = None
        self.token: Optional[str] = None
        self.base_url = "https://api.mail.tm"
    
    def create_email(self) -> str:
        import random, string
        r = self.s.get(f"{self.base_url}/domains", timeout=30)
        data = r.json()
        domains = data if isinstance(data, list) else data.get("hydra:member", [])
        if not domains:
            raise RuntimeError("无法获取邮箱域名")
        domain = domains[0]["domain"]
        
        username = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        self.email = f"{username}@{domain}"
        self.password = "".join(random.choices(string.ascii_letters + string.digits, k=16))
        
        r = self.s.post(f"{self.base_url}/accounts", json={"address": self.email, "password": self.password}, timeout=30)
        if r.status_code not in [200, 201]:
            raise RuntimeError(f"创建邮箱失败: {r.text}")
        
        r = self.s.post(f"{self.base_url}/token", json={"address": self.email, "password": self.password}, timeout=30)
        self.token = r.json().get("token")
        print(f"[邮箱] 创建临时邮箱: {self.email}")
        return self.email
    
    def wait_for_code(self, timeout: int = 120, pattern: str = r"[A-Z0-9]{3}-[A-Z0-9]{3}") -> Optional[str]:
        print(f"[邮箱] 等待 Grok 验证码邮件... (超时: {timeout}s)")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                r = self.s.get(f"{self.base_url}/messages", headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
                messages = r.json().get("hydra:member", [])
                
                for msg in messages:
                    msg_id = msg.get("id")
                    r2 = self.s.get(f"{self.base_url}/messages/{msg_id}", headers={"Authorization": f"Bearer {self.token}"}, timeout=30)
                    msg_detail = r2.json()
                    body = msg_detail.get("text", "") or msg_detail.get("html", "")
                    
                    # Grok验证码格式: XXX-XXX (6位，包含字母和数字)
                    m = re.search(pattern, body)
                    if m:
                        code = m.group(0)
                        print(f"[邮箱] 找到验证码: {code}")
                        return code
                
                print(f"[邮箱] 等待中... ({int(time.time()-start)}s)")
                time.sleep(5)
            except Exception as e:
                print(f"[邮箱] 检查邮件出错: {e}")
                time.sleep(5)
        
        print("[邮箱] 等待验证码超时")
        return None


def register_grok(proxy: Optional[str] = None) -> dict:
    print("=" * 60)
    print("开始注册 Grok (x.ai) 账号")
    print("=" * 60)
    
    mailbox = MailTm(proxy=proxy)
    email = mailbox.create_email()
    
    from platforms.grok.protocol_mailbox import GrokProtocolMailboxWorker
    
    print(f"\n[注册] 开始 Grok 注册流程...")
    try:
        worker = GrokProtocolMailboxWorker(proxy=proxy, log_fn=print)
        
        result = worker.run(
            email=email,
            password=None,
            otp_callback=mailbox.wait_for_code
        )
        
        return {
            "success": True,
            "email": result["email"],
            "password": result.get("password", ""),
            "sso": result.get("sso", ""),
            "sso_rw": result.get("sso_rw", ""),
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    proxy = None
    print(f"[配置] 使用代理: {proxy}" if proxy else "[配置] 不使用代理 (直接连接)")
    
    result = register_grok(proxy=proxy)
    
    print("\n" + "=" * 60)
    if result["success"]:
        print("✅ Grok 注册成功！")
        print(f"邮箱: {result['email']}")
        print(f"密码: {result.get('password', 'N/A')}")
        print(f"SSO: {result.get('sso', 'N/A')[:60]}...")
        
        with open("grok_accounts.txt", "a") as f:
            f.write(f"{result['email']}|{result.get('password', '')}|{result.get('sso', '')}\n")
        print("账号已保存到 grok_accounts.txt")
    else:
        print("❌ Grok 注册失败")
        print(f"错误: {result.get('error', 'Unknown error')}")
    print("=" * 60)
