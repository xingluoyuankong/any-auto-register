import requests, re
lines = open('ms_pool.txt','r',encoding='utf-8').readlines()
email = lines[0].strip().split('----')[0]
cid = lines[0].strip().split('----')[2]
rt = lines[0].strip().split('----')[3]
r = requests.post('https://login.microsoftonline.com/common/oauth2/v2.0/token',data={'client_id':cid,'refresh_token':rt,'grant_type':'refresh_token','scope':'https://graph.microsoft.com/Mail.Read'},timeout=10)
token = r.json()['access_token']
r2 = requests.get('https://graph.microsoft.com/v1.0/me/messages?$top=10&$orderby=receivedDateTime%20desc&$search=%22tavily%20OR%20verify%22',headers={'Authorization':f'Bearer {token}'},timeout=10)
if r2.status_code == 200:
    msgs = r2.json().get('value',[])
    print(f'{len(msgs)} messages found')
    for m in msgs:
        print(f'  [{m.get("receivedDateTime","")[:19]}] {m.get("subject","")[:80]}')
        body = m.get('bodyPreview','') or ''
        urls = re.findall(r'https?://[^\s<>\"\']+' ,body)
        for u in urls:
            if any(k in u.lower() for k in ['verify','confirm','tavily','auth0','continue','email-verification']):
                print(f'    VERIFY LINK: {u[:150]}')
else:
    print(f'Search failed: {r2.status_code}')
    r3 = requests.get('https://graph.microsoft.com/v1.0/me/messages?$top=10&$orderby=receivedDateTime%20desc',headers={'Authorization':f'Bearer {token}'},timeout=10)
    msgs = r3.json().get('value',[])
    for m in msgs:
        s = m.get('subject','')[:80]
        print(f'  [{m.get("receivedDateTime","")[:19]}] {s}')
