import httpx,time,statistics,json
from pathlib import Path
from math import ceil
def bench():
    report={}
    with httpx.Client(base_url='http://127.0.0.1:8766/api/v1/',trust_env=False) as c:
        for label,path,params in [('default','items',{}),('category','items',{'category':'3-way match, invoice after GR'}),('page100','items',{'page_size':100}),('dfg','dfg',{'category':'3-way match, invoice after GR','time_mode':'strict'})]:
            t=[]
            c.get(path,params=params).raise_for_status()
            for _ in range(30):
                start=time.perf_counter()
                r=c.get(path,params=params)
                r.raise_for_status()
                t.append((time.perf_counter()-start)*1000)
            report[label]=dict(n=len(t),p95_ms=round(sorted(t)[ceil(.95*len(t))-1],2),median_ms=round(statistics.median(t),2),last_bytes=len(r.content))
        report['version']=c.get('meta').json()['meta']['dataset_version']
    print(report)
    Path(__file__).with_name('bench.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':bench()
