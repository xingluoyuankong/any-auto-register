import os
import random
import string
import time
from typing import Optional, Any

from curl_cffi import requests

from core.base_mailbox import Mailbox, MailboxAccount

# 从 gpt.py 移植过来的配置加载逻辑
def _load_dotenv(path: str = ".env") -> None:
    if not os.path.exists(path):
        # 尝试从上层目录寻找 .env
        path = os.path.join("..", path)
        if not os.path.exists(path):
            print(f"[GptPyMailbox] .env 文件未找到: {os.path.abspath(path)}")
            return

    try:
        with open(path, "r", encoding="utf-8") as handle:
            for raw in handle:
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                if not key or key in os.environ:
                    continue
                value = value.strip()
                if len(value) >= 2 and value[0] == value[-1] and value[0] in {'\"', "'"}:
                    value = value[1:-1]
                os.environ[key] = value
    except Exception as e:
        print(f"[GptPyMailbox] 加载 .env 文件时出错: {e}")

_load_dotenv(os.path.join(os.path.dirname(__file__), '..', '..', '..', '.env'))

MAIL_DOMAIN = os.getenv("MAIL_DOMAIN", "")
MAIL_WORKER_BASE = os.getenv("MAIL_WORKER_BASE", "").rstrip("/")
MAIL_ADMIN_PASSWORD = os.getenv("MAIL_ADMIN_PASSWORD", "")

class GptPyMailboxAccount(MailboxAccount):
    def __init__(self, email: str, token: str):
        super().__init__(email=email, password="", account_id=token)
        self.token = token

class GptPyMailboxService(Mailbox):
    """
    一个适配器，将 gpt.py 的邮箱获取和验证码逻辑封装成 any-auto-register 的 Mailbox 接口。
    """

    def __init__(self, proxies: Optional[dict] = None):
        super().__init__(
            service_type="gpt_py_mailer",
            display_name="GPT.py Mailer",
            is_manual=False,
            is_enabled=True,
        )
        self.proxies = proxies
        if not all([MAIL_DOMAIN, MAIL_WORKER_BASE, MAIL_ADMIN_PASSWORD]):
            raise ValueError("[GptPyMailbox] 缺少关键环境变量: MAIL_DOMAIN, MAIL_WORKER_BASE, or MAIL_ADMIN_PASSWORD")

    def create_account(self, **kwargs: Any) -> GptPyMailboxAccount:
        """生成一个新的临时邮箱地址。"""
        prefix = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        email = f"{prefix}@{MAIL_DOMAIN}"
        # 在这个模型中，token 就是 email 本身，用于后续操作
        token = email
        print(f"[GptPyMailbox] 创建邮箱: {email}")
        return GptPyMailboxAccount(email=email, token=token)

    def wait_for_code(
        self,
        account: GptPyMailboxAccount,
        keyword: str = "",
        timeout: int = 120,
        before_ids: Optional[set] = None,
        code_pattern: Optional[str] = None,
        log_fn: Optional[Any] = print,
    ) -> Optional[str]:
        """轮询 Cloudflare Worker 获取验证码。"""
        headers = {
            "x-admin-auth": MAIL_ADMIN_PASSWORD,
            "Content-Type": "application/json",
        }
        seen_ids = before_ids if before_ids is not None else set()
        if log_fn:
            log_fn(f"[GptPyMailbox] 等待邮箱 {account.email} 的验证码 (最多 {timeout}s)...", end="", flush=True)

        start_time = time.time()
        while time.time() - start_time < timeout:
            if log_fn:
                log_fn(".", end="", flush=True)
            try:
                res = requests.get(
                    f"{MAIL_WORKER_BASE}/admin/mails",
                    params={"limit": 5, "offset": 0, "address": account.email},
                    headers=headers,
                    proxies=self.proxies,
                    impersonate="safari",
                    verify=True,
                    timeout=15,
                )
                if res.status_code == 200:
                    j = res.json()
                    results = j.get("results") or []
                    for mail in results:
                        mail_id = mail.get("id")
                        if mail_id in seen_ids:
                            continue
                        seen_ids.add(mail_id)
                        raw = mail.get("raw") or ""
                        content = raw
                        subj_match = re.search(r"^Subject:\s*(.+)$", raw, re.MULTILINE)
                        if subj_match:
                            content = subj_match.group(1) + "\n" + raw
                        
                        # 使用传入的 code_pattern 或默认正则
                        pattern_to_use = code_pattern or r"(?<!\d)(\d{6})(?!\d)"
                        code_match = re.search(pattern_to_use, content, re.IGNORECASE | re.DOTALL)
                        if code_match:
                            code = code_match.group(1)
                            if log_fn:
                                log_fn(f" 抓到啦! 验证码: {code}")
                            return code
            except Exception as e:
                if log_fn:
                    log_fn(f"\n[GptPyMailbox] 轮询时出错: {e}")

            time.sleep(3)

        if log_fn:
            log_fn(" 超时，未收到验证码")
        return None

    def delete_account(self, account: GptPyMailboxAccount, **kwargs: Any) -> None:
        """清理该邮箱地址的所有邮件。"""
        headers = {
            "x-admin-auth": MAIL_ADMIN_PASSWORD,
            "Content-Type": "application/json",
        }
        try:
            res = requests.get(
                f"{MAIL_WORKER_BASE}/admin/mails",
                params={"limit": 50, "offset": 0, "address": account.email},
                headers=headers,
                proxies=self.proxies,
                impersonate="safari",
                verify=True,
                timeout=15,
            )
            if res.status_code == 200:
                for mail in (res.json().get("results") or []):
                    mail_id = mail.get("id")
                    if mail_id:
                        requests.delete(
                            f"{MAIL_WORKER_BASE}/admin/mails/{mail_id}",
                            headers=headers,
                            proxies=self.proxies,
                            impersonate="safari",
                            verify=True,
                            timeout=10,
                        )
            print(f"[GptPyMailbox] 邮箱 {account.email} 的邮件已清理")
        except Exception as e:
            print(f"[GptPyMailbox] 清理临时邮箱时出错: {e}")
