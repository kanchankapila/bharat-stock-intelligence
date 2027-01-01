import sys,time,json
import requests
s=requests.Session(); s.headers.update({"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36","Accept":"application/json,*/*","Referer":"https://www.nseindia.com/companies-listing/corporate-filings-actions"})
s.get("https://www.nseindia.com/companies-listing/corporate-filings-actions",timeout=15)
out=[]
for y in range(2010,2027):
    r=s.get("https://www.nseindia.com/api/corporates-corporateActions",params={"index":"equities","from_date":f"01-01-{y}","to_date":f"31-12-{y}"},timeout=40)
    try: j=r.json()
    except Exception: print(y,r.status_code,"not json"); break
    j=j if isinstance(j,list) else j.get("data",[])
    k=[x for x in j if any(w in (x.get("subject") or "").lower() for w in("demerger","rights","arrangement","spin"))]
    out+=k; print(y,len(j),"kept",len(k)); time.sleep(1)
json.dump(out,open(sys.argv[1],"w"))
