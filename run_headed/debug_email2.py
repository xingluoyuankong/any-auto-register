"""查 andrewmar 邮箱 - 之前发过 N 次 Trae Send Code"""
import sys, json, re, requests
from pathlib import Path

GRAPH = 'https://graph.microsoft.com/v1.0'

# 找 andrew 账号
acc = None
for f in Path(r'E:/API获取工具/批量注册邮箱/已经使用').rglob('*.txt'):
    c = f.read_text(encoding='utf-8').strip()
    if not c or 'andrewmar' not in c: continue
    p = c.split('----')
    acc = {'email': p[0], 'password': p[1], 'client_id': p[2], 'refresh_token': p[3]}
    break

if not acc:
    print('NOT FOUND')
    sys.exit(1)

# token
r = requests.post('https://login.microsoftonline.com/consumers/oauth2/v2.0/token', data={
    'client_id': acc['client_id'], 'grant_type': 'refresh_token',
    'refresh_token': acc['refresh_token'], 'scope': 'offline_access https://graph.microsoft.com/Mail.Read'
}, timeout=10)
token = r.json()['access_token']
print(f'Token OK. Checking andrewmarfhuvn1l8bwkng...')

for fname, fid in [('INBOX', 'inbox'), ('JUNK', 'junkemail')]:
    r = requests.get(f'{GRAPH}/me/mailFolders/{fid}/messages', params={
        '$top': 15, '$select': 'id,subject,from,bodyPreview,body,receivedDateTime',
        '$orderby': 'receivedDateTime desc'
    }, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'}, timeout=15)
    
    if r.status_code != 200:
        print(f'{fname}: HTTP {r.status_code}')
        continue
    
    msgs = r.json().get('value', [])
    print(f'\n=== {fname}: {len(msgs)} ===')
    for i, m in enumerate(msgs):
        subj = m.get('subject', '')[:80]
        rcv = m.get('receivedDateTime', '')[:19]
        body_pre = (m.get('bodyPreview', '') or '')[:120]
        body_obj = m.get('body', {}) or {}
        body_c = (body_obj.get('content', '') or '') if isinstance(body_obj, dict) else ''
        body_clean = re.sub(r'<[^>]+>', ' ', body_c)[:200]
        fr = (m.get('from', {}) or {}).get('emailAddress', {}) or {}
        fr_addr = fr.get('address', '')
        
        combined = f'{subj} {body_pre} {body_clean}'
        codes = re.findall(r'\b(\d{6})\b', combined)
        cn = re.findall(r'(?:验证码|verification code|code is)[^0-9]*?(\d{6})', combined, re.I)
        
        print(f'[{i}] {rcv} | {fr_addr} | {subj[:60]}')
        if codes:
            print(f'    >>> CODES: {codes}')
        if cn:
            print(f'    >>> CN: {cn}')
