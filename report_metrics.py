"""Recompute report exhibits from the local read-only API snapshot."""
from pathlib import Path
import sqlite3,json,math
from collections import Counter,defaultdict
from datetime import datetime
from contextlib import closing
ROOT=Path(__file__).resolve().parent
def days(a,b):
    return (datetime.fromisoformat(b[:-1])-datetime.fromisoformat(a[:-1])).total_seconds()/86400
def dist(xs):
    x=sorted(xs)
    return [len(x)]+[round(x[math.ceil(p*len(x))-1],2) for p in (.5,.9,.95)]
def calculate(db):
    q=db.execute
    out=dict(version=q('select version from snapshot').fetchone()[0],
        scale=q('select count(*),count(distinct doc),count(distinct vendor),count(distinct company),sum(event_count),sum(simple) from items').fetchone(),
        types=list(q('select category,count(*),sum(simple),sum(early),sum(has_ses) from items group by category')))
    durations=defaultdict(list)
    for cat,gr,ir,cl in q('select category,gr,ir,cl from items where simple=1'):
        durations[cat].append(days(ir,cl))
        durations['all'].append(days(ir,cl))
        if ir<gr:
            durations['advance'].append(days(ir,cl))
            durations['to_receipt'].append(days(ir,gr))
            durations['after_receipt'].append(days(gr,cl))
    out['days']={k:dist(v) for k,v in durations.items()}
    out['sequence']=q('select sum(ir<gr),sum(cl<ir),sum(cl<gr),sum(early and ir<gr),sum(early) from items where simple=1').fetchone()
    hits=defaultdict(set)
    docs={}
    for key,doc,act in q("""select case_id,doc,activity from events join items using(case_id)
        where activity in ('Change Price','Change Quantity','Cancel Invoice Receipt','Cancel Goods Receipt')
        group by case_id,doc,activity having count(distinct ts)>=2
        union all select case_id,doc,'early' from items where early=1"""):
        hits[key].add(act);docs[key]=doc
    out['rules']=Counter(a for h in hits.values() for a in h)
    out['multiplicity']=Counter(len(h) for h in hits.values())
    out['union']=[len(hits),len(set(docs.values())),sum(map(len,hits.values()))]
    out['early_docs']=len({docs[k] for k in hits if 'early' in hits[k]})
    out['both_changes']=sum({'Change Price','Change Quantity'}<=h for h in hits.values())
    out['long_wait']=q("""select count(*),sum(ir<gr),sum(julianday(gr)-julianday(ir)>=0.5*(julianday(cl)-julianday(ir)))
        from items where simple=1 and early=0 and julianday(cl)-julianday(ir)>=90""").fetchone()
    out['segments']={
        'multi_rule_cases':sum(len(h)>=2 for h in hits.values()),
        'advance_with_early':q('select count(*) from items where simple=1 and ir<gr and early=1').fetchone()[0],
        'long_wait_by_category':dict(q('''select category,count(*) from items where simple=1 and early=0
            and julianday(cl)-julianday(ir)>=90 group by category'''))}
    out['examples']=list(q("""select case_id,seq,activity,ts from events where case_id in ('2000013508_00001','4507030019_00110')
        and activity in ('Record Invoice Receipt','Record Goods Receipt','Clear Invoice','Remove Payment Block') order by case_id,seq"""))
    return out
if __name__=='__main__':
    with closing(sqlite3.connect((ROOT/'api.db').as_uri()+'?mode=ro',uri=True)) as db:
        report=calculate(db)
    data=json.dumps(report,ensure_ascii=False,indent=2)
    (ROOT/'docs'/'exhibits.json').write_text(data,encoding='utf8')
    print(report)
