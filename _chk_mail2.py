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
# get all messages with full body
r2=requests.get('https://graph.microsoft.com/v1.0/me/messages?$top=10&$orderby=receivedDateTime desc&$select=id,subject,body,receivedDateTime,bodyPreview',headers={'Authorization':f'Bearer {tok}'})
msgs=r2.json().get('value',[])
for m in msgs:
    body=m.get('body',{}).get('content','')
    preview=m.get('bodyPreview','')
    d=m.get('receivedDateTime','')[:19]
    s=m.get('subject','')
    print(f'[{d}] {s}')
    # extract from both body and preview
    for src_name, src_text in [('body',body), ('preview',preview)]:
        urls=re.findall(r'https?://[^\s<>"\')\\]{15,}',src_text)
        for u in urls:
            ul=u.lower()
            if any(ext in ul for ext in ['.png','.jpg','.svg','.ico','icon-mail']): continue
            if len(u)<30: continue
            print(f'  [{src_name}] {u[:200]}')
    if not any(c for c in [body,preview]):
        print(f'  (empty body)')
