"""
Outlook 验证码获取 — 借鉴 ngrok/ZO/龙猫 三个项目
核心: receivedDateTime 时间过滤 + /me/messages/inbox/junkemail 三端点查询
"""
import time, re, requests
from pathlib import Path
from typing import Optional, List

OUTLOOK_DIR = Path(r"E:\API获取工具\批量注册邮箱\已经使用")
GRAPH = "https://graph.microsoft.com/v1.0"
SLEEP = 3
TIMEOUT = 300

def _load_accounts() -> List[dict]:
    accs = []
    for f in OUTLOOK_DIR.rglob("*.txt"):
        try:
            c = f.read_text(encoding="utf-8").strip()
            if not c: continue
            p = c.split("----")
            if len(p) < 4: continue
            e, pw, cid, rt = p[0].strip(), p[1].strip(), p[2].strip(), p[3].strip()
            if "@" not in e or not rt: continue
            accs.append({"email": e, "password": pw, "client_id": cid, "refresh_token": rt})
        except: pass
    return accs

def _get_token(email: str, cid: str, rt: str) -> Optional[str]:
    # 借鉴 ngrok: 多端点尝试
    for url, scope in [
        ("https://login.microsoftonline.com/consumers/oauth2/v2.0/token",
         "https://graph.microsoft.com/.default offline_access"),
        ("https://login.microsoftonline.com/common/oauth2/v2.0/token",
         "https://graph.microsoft.com/.default offline_access"),
    ]:
        try:
            r = requests.post(url, data={"client_id": cid, "grant_type": "refresh_token",
                "refresh_token": rt, "scope": scope}, timeout=15)
            if r.status_code == 200:
                t = r.json().get("access_token", "")
                if t: return t
        except: continue
    return None

def _fetch_all_msgs(token: str, top=50) -> List[dict]:
    """不过滤时间，拉取所有邮件"""
    url = f"{GRAPH}/me/messages?$top={top}&$select=id,subject,from,bodyPreview,body,receivedDateTime&$orderby=receivedDateTime desc"
    try:
        r = requests.get(url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"}, timeout=15)
        if r.status_code == 200:
            return r.json().get("value", [])
    except: pass
    return []

def _extract_code(msg: dict) -> Optional[str]:
    """借鉴龙猫/ZO/ngrok: 从邮件全文提取验证码"""
    subj = (msg.get("subject", "") or "")
    prev = (msg.get("bodyPreview", "") or "")
    body = msg.get("body", {}) or {}
    body_c = (body.get("content", "") or "") if isinstance(body, dict) else ""
    body_c = re.sub(r'<[^>]+>', ' ', body_c)
    full = f"{subj} {prev} {body_c}"
    
    # 1. 6位数字 (最常见: OpenAI, ByteDance等)
    codes = re.findall(r'\b(\d{6})\b', full)
    for c in codes:
        if c != "000000":
            return c
    
    # 2. 6位字母数字代码 (如 Grok: PSN-N7W)
    codes = re.findall(r'\b([A-Z0-9]{3}-[A-Z0-9]{3})\b', full, re.IGNORECASE)
    if codes:
        return codes[0]
    
    # 3. confirmation code / verification code 上下文
    for pat in [r'(?:confirmation\s*code|verification\s*code|security\s*code|code\s*is)[^0-9A-Z]*([A-Z0-9]{3}[- ][A-Z0-9]{3})', 
                r'(?:code|验证码)[^0-9]*?(\d{4,8})']:
        m = re.search(pat, full, re.IGNORECASE)
        if m:
            return m.group(1)
    
    # 4. 4-8位数字 (兜底)
    codes = re.findall(r'\b(\d{4,8})\b', full)
    for c in codes:
        if not c.startswith("00") and c != "0000":
            return c
    
    return None

class OutlookEmailHelper:
    def __init__(self):
        global _ACCOUNTS, _IDX
        if not _ACCOUNTS:
            _ACCOUNTS = _load_accounts()
        self._accounts = _ACCOUNTS
        self._token = None
        self._email = None
        self._after = 0
        self._known = set()
        self._log = print  # 可替换为 logger.info
    
    def _p(self, msg):
        self._log(msg)
    
    def get_next_email(self) -> str:
        """获取下一个可用邮箱"""
        global _IDX
        _IDX = (_IDX + 3) % len(self._accounts)
        self._after = time.time()
        self._known = set()

        for _ in range(len(self._accounts)):
            idx = _IDX % len(self._accounts)
            _IDX += 1
            acc = self._accounts[idx]
            t = _get_token(acc["email"], acc["client_id"], acc["refresh_token"])
            if t:
                self._token = t
                self._email = acc["email"]
                print(f"[Outlook] {acc['email']}")
                return acc["email"]
            else:
                print(f"[Outlook] {acc['email']} token过期")
        raise RuntimeError("无可用Outlook邮箱")
    
    def mark_send_time(self):
        """Send Code 点击后调用：仅记录时间，不预标记邮件ID"""
        self._after = time.time()
        self._known = set()  # 清空！在 wait_for_code 中实时标记
        print(f"[Outlook] Send Code at {time.strftime('%H:%M:%S', time.localtime(self._after))}")
    
    def wait_for_code(self, timeout: int = 300) -> Optional[str]:
        """借鉴 ngrok: 三端点轮询 + 时间过滤"""
        if not self._token:
            raise RuntimeError("请先调用 get_next_email()")

        deadline = time.time() + timeout
        checked = 0

        while time.time() < deadline:
            time.sleep(SLEEP)
            checked += 1
            
            # 借鉴 ngrok: Graph API 时间过滤 + 三端点
            import urllib.parse
            filt = f"receivedDateTime ge {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(self._after-120))}"
            qs = f"?$filter={urllib.parse.quote(filt)}&$top=20&$select=id,subject,from,bodyPreview,body,receivedDateTime&$orderby=receivedDateTime desc"
            
            for label, ep in [
                ("ALL", "/me/messages"),
                ("INBOX", "/me/mailFolders/inbox/messages"),
                ("JUNK", "/me/mailFolders/junkemail/messages"),
            ]:
                try:
                    r = requests.get(f"{GRAPH}{ep}{qs}", headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"}, timeout=10)
                    if r.status_code != 200: continue
                    msgs = r.json().get("value", [])
                except: continue
                
                for msg in msgs:
                    mid = msg.get("id", "")
                    if mid in self._known: continue
                    self._known.add(mid)
                    
                    code = _extract_code(msg)
                    if code:
                        subj = (msg.get("subject", "") or "")[:50]
                        print(f"[Outlook] 验证码:{code} [{label}] {subj}")
                        return code
                    
                    subj = (msg.get("subject", "") or "")[:50]
                    fr = (msg.get("from",{}) or {}).get("emailAddress",{}) or {}
                    addr = fr.get("address","") or ""
                    print(f"[Outlook] 新邮件[{label}] {addr} | {subj}")
            
            print(f"[Outlook] 查{checked}次/{time.time()-self._after:.0f}s 已知{len(self._known)}封")
        
        print(f"[Outlook] 超时({timeout}秒)")
        return None

    def wait_for_link(self, timeout: int = 180, keyword: str = None) -> Optional[str]:
        """等待验证链接(魔法链接)，适用于Tavily等用链接验证的平台"""
        if not self._token:
            raise RuntimeError("请先调用 get_next_email()")

        deadline = time.time() + timeout
        checked = 0
        _img_cdn = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".css", ".woff", ".woff2")
        _first_check = True  # 第一次不过滤时间, 直接扫最新邮件

        while time.time() < deadline:
            time.sleep(SLEEP)
            checked += 1

            import urllib.parse
            if _first_check:
                qs = "?$top=20&$select=id,subject,bodyPreview,body,receivedDateTime&$orderby=receivedDateTime desc"
                _first_check = False
            else:
                filt = f"receivedDateTime ge {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(self._after-120))}"
                qs = f"?$filter={urllib.parse.quote(filt)}&$top=20&$select=id,subject,bodyPreview,body,receivedDateTime&$orderby=receivedDateTime desc"

            for ep in ["/me/messages", "/me/mailFolders/inbox/messages", "/me/mailFolders/junkemail/messages"]:
                try:
                    r = requests.get(f"{GRAPH}{ep}{qs}", headers={"Authorization": f"Bearer {self._token}", "Accept": "application/json"}, timeout=10)
                    if r.status_code != 200: continue
                    msgs = r.json().get("value", [])
                except: continue

                for msg in msgs:
                    mid = msg.get("id", "")
                    if mid in self._known: continue
                    self._known.add(mid)

                    body = (msg.get("bodyPreview", "") or "") + " " + (msg.get("body", {}).get("content", "") or "")
                    subj = (msg.get("subject", "") or "")
                    combined = subj + " " + body

                    # keyword 过滤（如果指定）
                    if keyword and keyword.lower() not in combined.lower():
                        continue

                    # 提取所有 URL
                    urls = re.findall(r'https?://[^\s<>"\')\]]{10,}', combined)
                    
                    # 智能排序: 验证链接优先
                    verify_links = []
                    other_links = []
                    for url in urls:
                        url_lower = url.lower()
                        # 跳过图片/CDN/字体资源
                        if any(url_lower.endswith(ext) or ("/cdn." in url_lower and ext in url_lower) for ext in _img_cdn):
                            continue
                        # 跳过像素追踪
                        if "/pixel" in url_lower or "/track/" in url_lower or "/beacon" in url_lower:
                            continue
                        
                        # 验证链接特征: Auth0的 email-verification, 或包含 ticket/code/token
                        is_verify = any(p in url_lower for p in [
                            "/u/email-verification", "email-verification", "ticket=",
                            "/continue?", "/authorize?", "/verify?", "/verification?"
                        ])
                        if is_verify:
                            verify_links.append(url)
                        elif "auth0.com" in url_lower or "tavily.com" in url_lower:
                            other_links.append(url)
                    
                    # 优先级: 验证链接 > auth0/tavily链接 > 其他
                    candidate_urls = verify_links + other_links + urls
                    for url in candidate_urls:
                        url_lower = url.lower()
                        if any(url_lower.endswith(ext) for ext in _img_cdn):
                            continue
                        # 只要不是明显的图片/CDN URL就返回
                        print(f"[Outlook] 验证链接: {url[:150]}")
                        return url

                    subj_short = subj[:50]
                    print(f"[Outlook] 新邮件(无验证链接) | {subj_short}")

            print(f"[Outlook] 查链接{checked}次/{time.time()-self._after:.0f}s")

        print(f"[Outlook] 链接超时({timeout}秒)")
        return None

_ACCOUNTS = []
_IDX = 2  # 跳过已用邮箱(chlking5qdolga55xepmmjo)
