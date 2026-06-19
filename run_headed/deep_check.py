"""深度检查 avery0408 的所有邮件和文件夹"""
import requests, re, json, time
from pathlib import Path

GRAPH = "https://graph.microsoft.com/v1.0"

# 找 avery
acc = None
for f in Path(r'E:/API获取工具/批量注册邮箱/已经使用').rglob('*.txt'):
    c = f.read_text(encoding='utf-8').strip()
    if not c or 'avery0408' not in c: continue
    p = c.split('----')
    acc = {'email': p[0], 'password': p[1], 'client_id': p[2], 'refresh_token': p[3]}
    break

if not acc: print("NOT FOUND"); exit()

# 获取 token
r = requests.post('https://login.microsoftonline.com/consumers/oauth2/v2.0/token', data={
    'client_id': acc['client_id'], 'grant_type': 'refresh_token',
    'refresh_token': acc['refresh_token'],
    'scope': 'https://graph.microsoft.com/.default offline_access'
}, timeout=15)
token = r.json()['access_token']

def req(url, label=""):
    try:
        r = requests.get(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'}, timeout=15)
        return r
    except Exception as e:
        print(f"  ERROR {label}: {e}")
        return None

# 1. 列出所有邮件文件夹
print("=" * 60)
print("1. 所有邮件文件夹:")
folders = []
r = req(f"{GRAPH}/me/mailFolders")
if r and r.status_code == 200:
    for f in r.json().get('value', []):
        name = f.get('displayName', '')
        fid = f.get('id', '')
        count = f.get('totalItemCount', 0)
        if count > 0 or name.lower() in ['junk', 'junk email', 'inbox', 'archive', 'other']:
            folders.append((name, fid, count))
            print(f"  {name}: {count}封 (id={fid})")

# 2. 查所有文件夹中的最近邮件（不过滤时间）
print("\n" + "=" * 60)
print("2. 每个文件夹最新5封邮件:")
for name, fid, count in folders:
    r = req(f"{GRAPH}/me/mailFolders/{fid}/messages?$top=5&$select=id,subject,from,bodyPreview,receivedDateTime&$orderby=receivedDateTime desc")
    if r and r.status_code == 200:
        msgs = r.json().get('value', [])
        print(f"\n--- {name} ({len(msgs)}封) ---")
        for m in msgs:
            subj = m.get('subject', '')[:70]
            rcv = m.get('receivedDateTime', '')[:19]
            prev = (m.get('bodyPreview', '') or '')[:80]
            fr = (m.get('from',{}) or {}).get('emailAddress',{}) or {}
            addr = fr.get('address','') or ''
            codes = re.findall(r'\b(\d{6})\b', f"{subj} {prev}")
            print(f"  {rcv} | {addr}")
            print(f"    {subj}")
            if codes: print(f"    >>> CODES: {codes} <<<")

# 3. 不过滤时间查所有邮件
print("\n" + "=" * 60)
print("3. /me/messages (全部邮件, 不过滤):")
r = req(f"{GRAPH}/me/messages?$top=30&$select=id,subject,from,bodyPreview,receivedDateTime&$orderby=receivedDateTime desc")
if r and r.status_code == 200:
    msgs = r.json().get('value', [])
    for m in msgs:
        subj = m.get('subject', '')[:80]
        rcv = m.get('receivedDateTime', '')[:19]
        prev = (m.get('bodyPreview', '') or '')[:100]
        fr = (m.get('from',{}) or {}).get('emailAddress',{}) or {}
        addr = fr.get('address','') or ''
        codes = re.findall(r'\b(\d{6})\b', f"{subj} {prev}")
        cn = re.findall(r'(?:验证码|verif|code|trae|byte|登录)[^0-9]*?(\d{6})', f"{subj} {prev}", re.I)
        print(f"  {rcv} | {addr}")
        print(f"    {subj}")
        if codes: print(f"    CODES: {codes}")
        if cn: print(f"    CN_CODES: {cn}")

# 4. 查今天全部新邮件
import urllib.parse
filt = "receivedDateTime ge 2026-06-15T00:00:00Z"
print(f"\n4. 今天 (UTC) 全部邮件:")
r = req(f"{GRAPH}/me/messages?$filter={urllib.parse.quote(filt)}&$top=50&$select=id,subject,from,bodyPreview,receivedDateTime&$orderby=receivedDateTime desc")
if r and r.status_code == 200:
    msgs = r.json().get('value', [])
    print(f"  共 {len(msgs)} 封")
    for m in msgs:
        subj = m.get('subject', '')[:80]
        rcv = m.get('receivedDateTime', '')[:19]
        prev = (m.get('bodyPreview', '') or '')[:120]
        fr = (m.get('from',{}) or {}).get('emailAddress',{}) or {}
        addr = fr.get('address','') or ''
        codes = re.findall(r'\b(\d{6})\b', f"{subj} {prev}")
        print(f"  {rcv} | {addr}")
        print(f"    {subj}")
        print(f"    preview: {prev[:50]}")
        if codes: print(f"    >>> CODES: {codes} <<<")
