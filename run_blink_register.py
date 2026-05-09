#!/usr/bin/env python3
"""
实际跑通 Blink 协议注册流程
获取可用的 Firebase Token
"""
import sys
import time
import re
from typing import Optional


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
        # 1. 获取可用域名
        r = self.s.get(f"{self.base_url}/domains", timeout=30)
        data = r.json()
        domains = data if isinstance(data, list) else data.get("hydra:member", [])
        if not domains:
            raise RuntimeError("无法获取邮箱域名")
        domain = domains[0]["domain"]
        
        # 2. 生成随机邮箱和密码
        username = "".join(random.choices(string.ascii_lowercase + string.digits, k=12))
        self.email = f"{username}@{domain}"
        self.password = "".join(random.choices(string.ascii_letters + string.digits, k=16))
        
        # 3. 创建账号
        r = self.s.post(
            f"{self.base_url}/accounts",
            json={"address": self.email, "password": self.password},
            timeout=30
        )
        if r.status_code not in [200, 201]:
            raise RuntimeError(f"创建邮箱失败: {r.text}")
        
        # 4. 获取token
        r = self.s.post(
            f"{self.base_url}/token",
            json={"address": self.email, "password": self.password},
            timeout=30
        )
        self.token = r.json().get("token")
        print(f"[邮箱] 创建临时邮箱: {self.email}")
        return self.email
    
    def wait_for_magic_link(self, timeout: int = 120) -> Optional[str]:
        """等待魔法链接邮件"""
        print(f"[邮箱] 等待魔法链接邮件... (超时: {timeout}s)")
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
                    
                    # 检查是否是 blink 的魔法链接邮件
                    if "magic" in subject.lower() or "blink" in subject.lower() or "sign" in subject.lower():
                        # 获取邮件详情
                        r2 = self.s.get(
                            f"{self.base_url}/messages/{msg_id}",
                            headers={"Authorization": f"Bearer {self.token}"},
                            timeout=30
                        )
                        msg_detail = r2.json()
                        body = msg_detail.get("text", "") or msg_detail.get("html", "")
                        
                        # 查找 magic_token
                        m = re.search(r'magic_token=([a-f0-9]{64})', body)
                        if m:
                            token = m.group(1)
                            print(f"[邮箱] 找到魔法链接 token: {token[:20]}...")
                            return token
                        
                        # 或者查找完整链接
                        m = re.search(r'https?://[^\s\"]+magic[^\s\"]*', body)
                        if m:
                            link = m.group(0)
                            print(f"[邮箱] 找到魔法链接: {link[:60]}...")
                            return link
                
                print(f"[邮箱] 等待中... ({int(time.time()-start)}s)")
                time.sleep(5)
                
            except Exception as e:
                print(f"[邮箱] 检查邮件出错: {e}")
                time.sleep(5)
        
        print("[邮箱] 等待魔法链接超时")
        return None


def register_blink(proxy: Optional[str] = None) -> dict:
    """
    实际注册 Blink 账号
    
    Returns:
        {"email": str, "token": str, "success": bool, "error": str}
    """
    print("=" * 60)
    print("开始注册 Blink 账号")
    print("=" * 60)
    
    # 1. 创建临时邮箱
    mailbox = MailTm(proxy=proxy)
    email = mailbox.create_email()
    
    # 2. 导入 Blink 注册模块
    from platforms.blink.protocol_mailbox import BlinkProtocolMailboxWorker
    
    # 3. 创建注册器
    print(f"\n[注册] 开始 Blink 注册流程...")
    try:
        worker = BlinkProtocolMailboxWorker(proxy=proxy, log_fn=print)
        
        # 4. 执行注册（带魔法链接回调）
        result = worker.run(
            email=email,
            link_callback=mailbox.wait_for_magic_link
        )
        
        # 5. 返回结果
        return {
            "success": True,
            "email": result["email"],
            "user_id": result.get("user_id", ""),
            "access_token": result.get("access_token", ""),
            "refresh_token": result.get("refresh_token", ""),
            "firebase_refresh_token": result.get("firebase_refresh_token", ""),
            "workspace_slug": result.get("workspace_slug", ""),
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    # 读取代理配置
    proxy = None
    use_proxy = len(sys.argv) > 1 and sys.argv[1] == "--proxy"
    
    if use_proxy:
        try:
            with open("proxies.txt", "r") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#"):
                        proxy = line
                        break
        except:
            pass
    
    print(f"[配置] 使用代理: {proxy}" if proxy else "[配置] 不使用代理 (直接连接)")
    
    # 执行注册
    result = register_blink(proxy=proxy)
    
    print("\n" + "=" * 60)
    if result["success"]:
        print("✅ Blink 注册成功！")
        print(f"邮箱: {result['email']}")
        print(f"用户ID: {result.get('user_id', 'N/A')}")
        print(f"Access Token: {result.get('access_token', 'N/A')[:40]}...")
        print(f"Workspace: {result.get('workspace_slug', 'N/A')}")
        
        # 保存到文件
        with open("blink_accounts.txt", "a") as f:
            f.write(f"{result['email']}|{result.get('access_token', '')}|{result.get('refresh_token', '')}\n")
        print("账号已保存到 blink_accounts.txt")
    else:
        print("❌ Blink 注册失败")
        print(f"错误: {result.get('error', 'Unknown error')}")
    print("=" * 60)
