#!/usr/bin/env python3
"""
实际跑通 Cursor 协议注册流程
获取可用的 WorkosCursorSessionToken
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
        """创建临时邮箱"""
        import random, string
        # 获取可用域名
        r = self.s.get(f"{self.base_url}/domains", timeout=30)
        data = r.json()
        domains = data if isinstance(data, list) else data.get("hydra:member", [])
        if not domains:
            raise RuntimeError("无法获取邮箱域名")
        domain = domains[0]["domain"]
        
        # 生成随机邮箱和密码
        username = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        self.email = f"{username}@{domain}"
        self.password = "".join(random.choices(string.ascii_letters + string.digits, k=16))
        
        # 创建账号
        r = self.s.post(
            f"{self.base_url}/accounts",
            json={"address": self.email, "password": self.password},
            timeout=30
        )
        if r.status_code not in [200, 201]:
            raise RuntimeError(f"创建邮箱失败: {r.text}")
        
        # 获取token
        r = self.s.post(
            f"{self.base_url}/token",
            json={"address": self.email, "password": self.password},
            timeout=30
        )
        self.token = r.json().get("token")
        print(f"[邮箱] 创建临时邮箱: {self.email}")
        return self.email
    
    def wait_for_code(self, timeout: int = 120, pattern: str = r"\d{6}") -> Optional[str]:
        """等待验证码邮件"""
        print(f"[邮箱] 等待 Cursor 验证码邮件... (超时: {timeout}s)")
        start = time.time()
        
        while time.time() - start < timeout:
            try:
                r = self.s.get(
                    f"{self.base_url}/messages",
                    headers={"Authorization": f"Bearer {self.token}"},
                    timeout=30
                )
                messages = r.json().get("hydra:member", [])
                
                for msg in messages:
                    msg_id = msg.get("id")
                    subject = msg.get("subject", "")
                    
                    # 检查是否是 Cursor 的邮件
                    if "cursor" in subject.lower() or "verification" in subject.lower():
                        # 获取邮件详情
                        r2 = self.s.get(
                            f"{self.base_url}/messages/{msg_id}",
                            headers={"Authorization": f"Bearer {self.token}"},
                            timeout=30
                        )
                        msg_detail = r2.json()
                        body = msg_detail.get("text", "") or msg_detail.get("html", "")
                        
                        # 查找6位验证码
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


def register_cursor(proxy: Optional[str] = None) -> dict:
    """
    实际注册 Cursor 账号
    """
    print("=" * 60)
    print("开始注册 Cursor 账号")
    print("=" * 60)
    
    # 1. 创建临时邮箱
    mailbox = MailTm(proxy=proxy)
    email = mailbox.create_email()
    
    # 2. 导入 Cursor 注册模块
    from platforms.cursor.protocol_mailbox import CursorProtocolMailboxWorker
    
    # 3. 创建注册器
    print(f"\n[注册] 开始 Cursor 注册流程...")
    try:
        worker = CursorProtocolMailboxWorker(proxy=proxy, log_fn=print)
        
        # 4. 执行注册
        result = worker.run(
            email=email,
            password=None,  # 自动生成
            otp_callback=mailbox.wait_for_code
        )
        
        # 5. 返回结果
        return {
            "success": True,
            "email": result["email"],
            "password": result.get("password", ""),
            "token": result.get("token", ""),
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    proxy = None
    
    print(f"[配置] 使用代理: {proxy}" if proxy else "[配置] 不使用代理 (直接连接)")
    
    # 执行注册
    result = register_cursor(proxy=proxy)
    
    print("\n" + "=" * 60)
    if result["success"]:
        print("✅ Cursor 注册成功！")
        print(f"邮箱: {result['email']}")
        print(f"密码: {result.get('password', 'N/A')}")
        print(f"Token: {result.get('token', 'N/A')[:60]}...")
        
        # 保存到文件
        with open("cursor_accounts.txt", "a") as f:
            f.write(f"{result['email']}|{result.get('password', '')}|{result.get('token', '')}\n")
        print("账号已保存到 cursor_accounts.txt")
    else:
        print("❌ Cursor 注册失败")
        print(f"错误: {result.get('error', 'Unknown error')}")
    print("=" * 60)
