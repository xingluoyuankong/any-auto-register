"""直接查 Outlook 邮件 - 诊断用"""
import sys, json, re, time, requests
from pathlib import Path
from datetime import datetime

CLIENT_ID = '14d82eec-204b-4c2f-b7e8-296a70dab67e'
GRAPH = 'https://graph.microsoft.com/v1.0'

# 读 avery 账号
acc = None
for f in Path(r'E:/API获取工具/批量注册邮箱/已经使用').rglob('*.txt'):
    c = f.read_text(encoding='utf-8').strip()
    if not c or 'avery0408' not in c: continue
    p = c.split('----')
    acc = {'email': p[0], 'password': p[1], 'client_id': p[2], 'refresh_token': p[3]}
    break

if not acc:
    print('Account not found!')
    sys.exit(1)

# 多策略获取token
token = None
for name, url, scope in [
    ('consumers', 'https://login.microsoftonline.com/consumers/oauth2/v2.0/token', 
     'offline_access https://graph.microsoft.com/Mail.Read'),
    ('common', 'https://login.microsoftonline.com/common/oauth2/v2.0/token',
     'offline_access https://graph.microsoft.com/Mail.Read'),
]:
    try:
        r = requests.post(url, data={
            'client_id': acc['client_id'], 'grant_type': 'refresh_token',
            'refresh_token': acc['refresh_token'], 'scope': scope
        }, timeout=10)
        if r.status_code == 200:
            token = r.json()['access_token']
            print(f'Token OK via {name}')
            break
        else:
            print(f'{name}: HTTP {r.status_code}')
    except Exception as e:
        print(f'{name}: {e}')

if not token:
    print('No token!')
    sys.exit(1)

# 查邮件
for folder, folder_id in [('INBOX', 'inbox'), ('JUNK', 'junkemail')]:
    params = {
        '$top': 10,
        '$select': 'id,subject,from,bodyPreview,body,receivedDateTime',
        '$orderby': 'receivedDateTime desc'
    }
    headers = {'Authorization': f'Bearer {token}', 'Accept': 'application/json'}
    
    r = requests.get(f'{GRAPH}/me/mailFolders/{folder_id}/messages',
                     params=params, headers=headers, timeout=15)
    
    if r.status_code != 200:
        print(f'{folder}: HTTP {r.status_code}: {r.text[:200]}')
        continue
    
    msgs = r.json().get('value', [])
    print(f'\n=== {folder}: {len(msgs)} messages ===')
    for i, m in enumerate(msgs):
        subj = m.get('subject', '')[:80]
        rcv = m.get('receivedDateTime', '')[:19]
        body_pre = (m.get('bodyPreview', '') or '')[:120]
        body_obj = m.get('body', {}) or {}
        body_content = (body_obj.get('content', '') or '') if isinstance(body_obj, dict) else ''
        body_clean = re.sub(r'<[^>]+>', ' ', body_content)[:200]
        fr = (m.get('from', {}) or {}).get('emailAddress', {}) or {}
        fr_addr = fr.get('address', '')
        
        combined = f'{subj} {body_pre} {body_clean}'
        # 找所有6位数字
        codes_6 = re.findall(r'\b(\d{6})\b', combined)
        # 中文验证码
        codes_cn = re.findall(r'(?:验证码|代码为)[^0-9]*?(\d{6})', combined)
        
        print(f'[{i}] {rcv} | from={fr_addr}')
        print(f'    subject: {subj}')
        print(f'    preview: {body_pre[:80]}')
        print(f'    6-digit codes: {codes_6}')
        print(f'    CN codes: {codes_cn}')
        print()
