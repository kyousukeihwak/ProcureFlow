from itertools import groupby
from functools import lru_cache
from typing import Optional,List,Dict
from pydantic import BaseModel

class Hit(BaseModel):
    case_id:str
    doc:str
    seq:int
    related_seq:int
    activity:str
    ts:str
    occurrences:int

class Report(BaseModel):
    version:str
    distinct_cases:int
    distinct_docs:int
    totals:Dict[str,int]
    rows:List[Hit]

RULES={'Change Price':'price','Change Quantity':'quantity','Cancel Goods Receipt':'cancel_gr','Cancel Invoice Receipt':'cancel_ir'}

def detect(events):
    for key,it in groupby(events,key=lambda x:x['case_id']):
        groups={}
        for r in it:
            groups.setdefault(r['activity'],{}).setdefault(r['ts'],r)
        def hit(a,b,n):
            return dict(case_id=key,doc=a['doc'],seq=a['seq'],related_seq=b['seq'],activity=a['activity'],ts=a['ts'],occurrences=n)
        for activity,kind in RULES.items():
            ordered=sorted(groups.get(activity,{}).values(),key=lambda x:x['ts'])
            if len(ordered)>=2:
                yield kind,hit(ordered[1],ordered[0],len(ordered))
        if 'Clear Invoice' in groups:
            a=next(iter(groups['Clear Invoice'].values()))
            if not a['early']:continue
            target=max(a['gr'],a['ir'])
            role='Record Goods Receipt' if target==a['gr'] else 'Record Invoice Receipt'
            yield 'early',hit(a,groups[role][target],1)

def engine(query):
    @lru_cache(maxsize=1)
    def calculate():
        rows=query("""select e.case_id,i.doc,e.seq,e.activity,e.ts,i.early,i.gr,i.ir
            from events e join items i using(case_id)
            where e.activity in ('Change Price','Change Quantity','Cancel Goods Receipt','Cancel Invoice Receipt')
            or (i.early=1 and e.activity in ('Clear Invoice','Record Goods Receipt','Record Invoice Receipt'))
            order by e.case_id,e.seq""")
        results={name:[] for name in ['early',*RULES.values()]}
        cases=set();docs=set()
        for k,r in detect(rows):
            results[k].append(r)
            cases.add(r['case_id']);docs.add(r['doc'])
        for v in results.values():v.sort(key=lambda x:(-x['occurrences'],x['case_id']))
        return results,len(cases),len(docs)
    return calculate
