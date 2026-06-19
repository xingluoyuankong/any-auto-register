import requests, json
from pathlib import Path

# 找 avery0408 的 refresh_token
rt = None
email = "avery0408hu26b8on6yw1zw@outlook.com"
for f in Path(r"E:/API获取工具/批量注册邮箱/已经使用").rglob("*.txt"):
    c = f.read_text(encoding="utf-8").strip()
    if email in c:
        p = c.split("----")
        cid = p[2].strip()
        rt = p[3].strip()
        break

body = {"email": email, "clientId": cid, "refreshToken": rt, "mailboxes": ["INBOX", "Junk"], "top": 30}
r = requests.post("http://127.0.0.1:17373/messages", json=body, timeout=30)
data = r.json()
print(f"Transport: {data.get('transport','?')}")
print(f"Messages: {len(data.get('messages',[]))}")
for m in data.get('messages', [])[:10]:
    subj = m.get('subject','')[:70]
    rcv = m.get('receivedDateTime','')[:19]
    prev = (m.get('bodyPreview','') or '')[:80]
    fr = (m.get('from',{}) or {}).get('emailAddress',{}) or {}
    addr = fr.get('address','') or ''
    mb = m.get('mailbox','?')
    print(f"\n[{mb}] {rcv} | {addr}")
    print(f"  {subj}")
    print(f"  {prev}")

# 也试 /code 端点
print("\n\n=== /code endpoint ===")
r2 = requests.post("http://127.0.0.1:17373/code", json={"email": email, "clientId": cid, "refreshToken": rt, "mailboxes": ["INBOX", "Junk"], "top": 30}, timeout=30)
d2 = r2.json()
print(f"Code: {d2.get('code','')}")
print(f"Transport: {d2.get('transport','')}")
