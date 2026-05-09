#!/usr/bin/env python3
"""
实际跑通 Cerebras 协议注册流程
获取可用的 API Key
"""
import sys
import time
import re
from typing import Optional

# 使用 mail.tm 服务 - 稳定可靠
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
        import requests
        # 1. 获取可用域名
        r = self.s.get(f"{self.base_url}/domains", timeout=30)
        data = r.json()
        # 处理不同的返回格式
        if isinstance(data, list) and len(data) > 0:
            domains = data
        elif isinstance(data, dict):
            domains = data.get("hydra:member", [])
        else:
            domains = []
        if not domains:
            raise RuntimeError("无法获取邮箱域名")
        domain = domains[0]["domain"]
        
        # 2. 生成随机邮箱和密码
        import random, string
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
    
    def wait_for_code(self, timeout: int = 120, pattern: str = r"\d{6}") -> Optional[str]:
        """等待验证码邮件"""
        print(f"[邮箱] 等待验证码邮件... (超时: {timeout}s)")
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
                    # 获取邮件详情
                    msg_id = msg.get("id")
                    r2 = self.s.get(
                        f"{self.base_url}/messages/{msg_id}",
                        headers={"Authorization": f"Bearer {self.token}"},
                        timeout=30
                    )
                    msg_detail = r2.json()
                    
                    subject = msg_detail.get("subject", "")
                    body = msg_detail.get("text", "") or msg_detail.get("html", "")
                    content = subject + " " + body
                    
                    # 查找验证码
                    m = re.search(pattern, content)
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


def register_cerebras(proxy: Optional[str] = None) -> dict:
    """
    实际注册 Cerebras 账号
    
    Returns:
        {"email": str, "api_key": str, "success": bool, "error": str}
    """
    print("=" * 60)
    print("开始注册 Cerebras 账号")
    print("=" * 60)
    
    # 1. 创建临时邮箱
    mailbox = MailTm(proxy=proxy)
    email = mailbox.create_email()
    
    # 2. 导入 Cerebras 注册模块
    from platforms.cerebras.core import CerebrasRegister
    from core.executors.protocol import ProtocolExecutor
    
    # 3. 创建执行器
    with ProtocolExecutor(proxy=proxy) as executor:
        # 4. 创建注册器
        reg = CerebrasRegister(executor=executor, log_fn=print)
        
        # 5. 发送 OTP
        print(f"\n[注册] 发送验证码到 {email}...")
        try:
            method_id = reg.step1_send_otp(email)
            print(f"[注册] 验证码已发送，method_id: {method_id[:30]}...")
        except Exception as e:
            return {"success": False, "error": f"发送验证码失败: {e}"}
        
        # 6. 等待邮箱验证码
        code = mailbox.wait_for_code(timeout=120, pattern=r"\d{6}")
        if not code:
            return {"success": False, "error": "未收到验证码邮件"}
        
        # 7. 验证 OTP
        print(f"\n[注册] 验证验证码: {code}")
        try:
            session = reg.step2_verify_otp(email, code, method_id)
            print(f"[注册] 验证成功，user_id: {session.get('user_id', 'N/A')}")
        except Exception as e:
            return {"success": False, "error": f"验证验证码失败: {e}"}
        
        # 8. 获取或创建 API Key
        print("\n[注册] 获取 API Key...")
        try:
            api_key = reg.step3_get_or_create_api_key()
            print(f"[注册] API Key 获取成功: {api_key[:20]}...")
        except Exception as e:
            return {"success": False, "error": f"获取 API Key 失败: {e}"}
        
        # 9. 验证 API Key 是否可用
        print("\n[注册] 验证 API Key...")
        import requests
        try:
            r = requests.get(
                "https://api.cerebras.ai/v1/models",
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=10,
                proxies={"http": proxy, "https": proxy} if proxy else None
            )
            if r.status_code == 200:
                print(f"[注册] API Key 验证成功！模型列表: {r.json().get('data', [])[:2]}")
            else:
                print(f"[注册] API Key 验证返回: {r.status_code}")
        except Exception as e:
            print(f"[注册] API Key 验证出错: {e}")
        
        return {
            "success": True,
            "email": email,
            "api_key": api_key,
            "user_id": session.get("user_id", ""),
            "session_token": session.get("session_token", ""),
        }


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
    result = register_cerebras(proxy=proxy)
    
    print("\n" + "=" * 60)
    if result["success"]:
        print("✅ Cerebras 注册成功！")
        print(f"邮箱: {result['email']}")
        print(f"API Key: {result['api_key']}")
        print(f"用户ID: {result.get('user_id', 'N/A')}")
        
        # 保存到文件
        with open("cerebras_accounts.txt", "a") as f:
            f.write(f"{result['email']}|{result['api_key']}\n")
        print("账号已保存到 cerebras_accounts.txt")
    else:
        print("❌ Cerebras 注册失败")
        print(f"错误: {result.get('error', 'Unknown error')}")
    print("=" * 60)
