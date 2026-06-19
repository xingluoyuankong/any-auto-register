import requests, re
lines = open('ms_pool.txt','r',encoding='utf-8').readlines()
email = lines[0].strip().split('----')[0]
cid = lines[0].strip().split('----')[2]
rt = lines[0].strip().split('----')[3]
r = requests.post('https://login.microsoftonline.com/common/oauth2/v2.0/token',data={'client_id':cid,'refresh_token':rt,'grant_type':'refresh_token','scope':'https://graph.microsoft.com/Mail.Read'},timeout=10)
token = r.json()['access_token']
r2 = requests.get('https://graph.microsoft.com/v1.0/me/messages?$top=5&$orderby=receivedDateTime%20desc',headers={'Authorization':f'Bearer {token}'},timeout=10)
msgs = r2.json().get('value',[])

# 找 "Verify your email" 邮件
for m in msgs:
    subj = m.get('subject','')
    if 'verify' in subj.lower():
        print(f"Subject: {subj}")
        print(f"Received: {m.get('receivedDateTime','')}")
        # 获取完整body
        msg_id = m.get('id','')
        r3 = requests.get(f'https://graph.microsoft.com/v1.0/me/messages/{msg_id}',headers={'Authorization':f'Bearer {token}'},timeout=10)
        full = r3.json()
        body_html = full.get('body',{}).get('content','')
        # 提取所有链接
        urls = re.findall(r'https?://[^\s<>\"\')\]]{10,}', body_html)
        print(f"\nTotal URLs: {len(urls)}")
        for u in urls:
            u2 = u.rstrip('.,;:!?')
            if len(u2) > 30 and not u2.endswith(('.png','.jpg','.gif','.svg','.css','.woff')):
                if any(k in u2.lower() for k in ['verify','confirm','tavily','auth0','continue','email']):
                    print(f"  >>> VERIFY: {u2[:200]}")
        print(f"\nBody preview: {(full.get('bodyPreview','') or '')[:300]}")
        break
