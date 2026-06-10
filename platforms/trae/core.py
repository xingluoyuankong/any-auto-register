"""Trae.ai 注册协议核心实现"""
import random, string
import json
from typing import Optional, Callable

from core.email.domain_guard import remember_blocked_mailbox_domain

BASE_URL = "https://ug-normal.trae.ai"
API_SG   = "https://api-sg-central.trae.ai"
AID      = "677332"
SDK_VER  = "2.1.10-tiktok"
VERIFY_FP = "verify_mmt7gooq_u1iacZ2Q_GkCW_4aPC_86Qf_nZN7GxQ7wzrX"


def _is_mailbox_domain_risk(text: str) -> bool:
    lower = str(text or "").lower()
    return (
        "mailbox domain" in lower
        or "stable mailbox domains" in lower
        or "change to other stable mailbox" in lower
    )


def _rand_password(n=14):
    chars = string.ascii_letters + string.digits + "!@#"
    return "".join(random.choices(chars, k=n))


def _base_params():
    return {
        "aid": AID,
        "account_sdk_source": "web",
        "sdk_version": SDK_VER,
        "language": "en",
        "verifyFp": VERIFY_FP,
    }


class TraeRegister:
    def __init__(self, executor, log_fn: Callable = print):
        self.ex = executor
        self.log = log_fn
        self._email = ""

    def step1_region(self):
        self.ex.post(f"{BASE_URL}/passport/web/region/",
                     params=_base_params(), data={"type": "2"})

    def step2_send_code(self, email: str):
        self._email = email
        self.log("发送验证码...")
        r = self.ex.post(f"{BASE_URL}/passport/web/email/send_code/",
                         params=_base_params(),
                         data={"type": "1", "email": email,
                               "password": "", "email_logic_type": "2"})
        if r.json().get("message") != "success":
            raise RuntimeError(f"send_code 失败: {r.text}")
        self.log("验证码已发送，等待邮件...")

    def step3_register(self, email: str, password: str, otp: str):
        self.log(f"提交注册... otp={otp}")
        r = self.ex.post(f"{BASE_URL}/passport/web/email/register_verify_login/",
                         params=_base_params(),
                         data={"type": "1", "email": email, "password": password,
                               "code": otp, "email_logic_type": "2"})
        j = r.json()
        if j.get("message") != "success" and not j.get("data", {}).get("user_id_str"):
            raise RuntimeError(f"register 失败: {r.text}")
        return j["data"]["user_id_str"]

    def step3_5_sync_session(self, email: str):
        """关键步骤：访问 Trae 主页同步 passport session 到 cloudide session

        浏览器注册后会自动跳转到 trae.ai，这个过程建立了 cloudide 所需的 cookies。
        协议模式需要手动访问主页来同步两个系统的 session。
        """
        self.log("同步 session 到 cloudide...")
        # 访问主页获取必要的 cookies
        self.ex.get("https://www.trae.ai/", headers={
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "accept-language": "en-US,en;q=0.9",
            "referer": f"{BASE_URL}/passport/web/email/signup/",
        })
        # 访问 dashboard 进一步建立 session
        self.ex.get("https://www.trae.ai/dashboard", headers={
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "referer": "https://www.trae.ai/",
        })
        self.log("session 同步完成")

    def step4_trae_login(self):
        self.log("建立 cloudide session...")
        r = self.ex.post(f"{BASE_URL}/cloudide/api/v3/trae/Login",
                         params={"type": "email"},
                         json={"UtmSource": "", "UtmMedium": "", "UtmCampaign": "",
                               "UtmTerm": "", "UtmContent": "", "BDVID": "",
                               "LoginChannel": "ide_platform"})
        self.log(f"  Login API status={r.status_code}")
        if r.status_code != 200:
            try:
                payload = r.json()
            except Exception:
                try:
                    payload = json.loads(r.text)
                except Exception:
                    payload = {}
            error = ((payload or {}).get("ResponseMetadata") or {}).get("Error") or {}
            data = error.get("Data") if isinstance(error.get("Data"), dict) else {}
            error_text = " ".join(
                str(value or "")
                for value in (
                    error.get("Code"),
                    error.get("StandardCode"),
                    error.get("Message"),
                    data.get("__Message.error") if isinstance(data, dict) else "",
                )
            )
            self.log(
                "[TraeRiskCheck] "
                f"code={error.get('Code') or '-'} "
                f"standard={error.get('StandardCode') or '-'} "
                f"message={error.get('Message') or '-'} "
                f"data_error={(data.get('__Message.error') if isinstance(data, dict) else '') or '-'}"
            )
            if _is_mailbox_domain_risk(error_text):
                remember_blocked_mailbox_domain(self._email, platform_name="trae", reason="Trae Login 20124 domain risk", log_fn=self.log)
            raise RuntimeError(f"Trae Login 失败: {r.text}")

    def step5_get_token(self):
        self.log("获取 Cloud-IDE JWT...")
        r = self.ex.post(f"{API_SG}/cloudide/api/v3/common/GetUserToken", json={})
        self.log(f"  GetUserToken status={r.status_code}")
        if r.status_code != 200:
            raise RuntimeError(f"GetUserToken 请求失败: status={r.status_code}, resp={r.text}")
        token = r.json().get("Result", {}).get("Token", "")
        if not token:
            raise RuntimeError(f"GetUserToken 返回空 token: {r.text}")
        self.log(f"  获取到 JWT (长度={len(token)})")
        return token

    def step6_check_login(self):
        self.log("检查登录状态...")
        r = self.ex.post(f"{BASE_URL}/cloudide/api/v3/trae/CheckLogin",
                         headers={"Authorization": f"Cloud-IDE-JWT {getattr(self, '_token', '')}"},
                         json={"GetAIPayHost": True, "GetNickNameEditStatus": True})
        if r.status_code != 200:
            self.log(f"  CheckLogin 失败: {r.status_code}")
        return r.json().get("Result", {})

    def step7_create_order(self, token: str):
        r = self.ex.post(f"{API_SG}/trae/api/v1/pay/create_order",
                         headers={"Authorization": f"Cloud-IDE-JWT {token}"},
                         json={"product_ids": ["2"],
                               "result_url": "https://www.trae.ai/account-setting"
                                             "?type=upgrade&identity=1#subscription"})
        self.log(f"  create_order status={r.status_code} resp={r.text[:200]}")
        if r.status_code != 200:
            raise RuntimeError(f"create_order 失败: status={r.status_code}, resp={r.text}")
        return r.json().get("order_info", {}).get("cashier_url", "")
