import requests, re
lines=open('ms_pool.txt','r',encoding='utf-8').readlines()
for line in lines:
    p=line.strip().split('----')
    if p[0]=='chlking5qdolga55xepmmjo@outlook.com':
        token=p[3]
        break
r=requests.post('https://login.microsoftonline.com/common/oauth2/v2.0/token',
    data={'client_id':'14d82eec-204b-4c2f-b7e8-296a70dab67e','refresh_token':token,'grant_type':'refresh_token','scope':'https://graph.microsoft.com/Mail.Read'})
tok=r.json().get('access_token','')
r2=requests.get('https://graph.microsoft.com/v1.0/me/messages?$top=20&$orderby=receivedDateTime desc',headers={'Authorization':f'Bearer {tok}'})
msgs=r2.json().get('value',[])
print(f'共{len(msgs)}封邮件')
for m in msgs[:10]:
    s=m.get('subject','')[:80];d=m.get('receivedDateTime','')[:19]
    b=(m.get('bodyPreview','') or '')[:500]
    print(f'[{d}] {s}')
    urls=re.findall(r'https?://[^\s<>"\'\\)\}\]]{15,}',b)
    for u in urls:
        ul=u.lower()
        if 'icon-mail.png' in ul: continue
        print(f'  URL: {u[:150]}')
