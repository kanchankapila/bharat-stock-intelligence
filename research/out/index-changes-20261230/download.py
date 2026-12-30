"""Download NSE Indices press releases (equity indices only) named on the public press-release page. Two files are missing there and come from
the exchange's own archive. download.py <page.html> <outdir>"""
import re,html,sys,time,json,pathlib,urllib.request
from datetime import datetime
t=open(sys.argv[1],encoding='utf8').read(); out=pathlib.Path(sys.argv[2])
it=re.findall(r'data-date="([^"]+)".*?<a href=\'?"?([^\'" >]+)[^>]*>(.*?)</a>',t,re.S)
bad=re.compile(r'fixed income|nifty IPO|bond|SDL|G-?sec|debt|T-?bill|SME|REIT|factsheet',re.I)
seen={};
for d,u,x in it:
    x=html.unescape(re.sub(r'\s+',' ',x)).strip(); y=int(d[-4:])
    if y>=2010 and not bad.search(x) and u.lower().endswith('.pdf'):
        seen.setdefault(u.split('/')[-1],dict(listed=datetime.strptime(d,'%b %d, %Y').date().isoformat(),url=u,title=x))
json.dump(seen,open(out/'index.json','w'),indent=0); print(len(seen))
fail=[]
for f,m in seen.items():
    p=out/f
    if p.exists(): continue
    time.sleep(1)
    for u in ('https://www.niftyindices.com'+m['url'],'https://nsearchives.nseindia.com/content/indices/'+f):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u.replace(' ','%20'),headers={'User-Agent':'Mozilla/5.0'}),timeout=40).read()
            if b[:4]==b'%PDF': p.write_bytes(b); break
        except OSError: pass
    else: fail.append(f)
print('failed',len(fail),fail)
