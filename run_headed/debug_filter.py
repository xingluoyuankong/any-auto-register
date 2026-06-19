import requests, re, json, urllib.parse
from pathlib import Path

acc = None
for f in Path(r'E:/API获取工具/批量注册邮箱/已经使用').rglob('*.txt'):
    c = f.read_text(encoding='utf-8').strip()
    if not c or 'andrewmar' not in c: continue
    p = c.split('----')
    acc = {'email': p[0], 'password': p[1], 'client_id': p[2], 'refresh_token': p[3]}
    break

r = requests.post('https://login.microsoftonline.com/consumers/oauth2/v2.0/token', data={
    'client_id': acc['client_id'], 'grant_type': 'refresh_token',
    'refresh_token': acc['refresh_token'],
    'scope': 'offline_access https://graph.microsoft.com/Mail.Read'
}, timeout=10)
token = r.json()['access_token']

# Filter today
filt = 'receivedDateTime ge 2026-06-15T00:00:00Z'
url = f"https://graph.microsoft.com/v1.0/me/messages?$filter={urllib.parse.quote(filt)}&$top=20&$select=id,subject,from,bodyPreview,receivedDateTime&$orderby=receivedDateTime desc"

r = requests.get(url, headers={'Authorization': f'Bearer {token}'}, timeout=15)
print(f'Status: {r.status_code}')
msgs = r.json().get('value', [])
print(f'Today ({acc["email"]}): {len(msgs)} messages')
for m in msgs:
    fr = (m.get('from',{}) or {}).get('emailAddress',{}) or {}
    addr = fr.get('address','') or ''
    subj = (m.get('subject','') or '')[:70]
    rcv = (m.get('receivedDateTime','') or '')[:19]
    prev = (m.get('bodyPreview','') or '')[:100]
    codes = re.findall(r'\b(\d{6})\b', f"{subj} {prev}")
    print(f'  {rcv} | {addr} | {subj}')
    if codes:
        print(f'    CODES: {codes}')
