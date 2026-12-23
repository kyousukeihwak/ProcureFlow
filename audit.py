"""Read-only audit of ProcureFlow inputs. Outputs are derived, never used to rewrite source."""
from build import ROOT,DEFAULT,HEADERS,check
import sqlite3,csv,json,re,os
from collections import Counter,defaultdict
from itertools import groupby
from datetime import datetime
from decimal import Decimal
from bisect import bisect_left,bisect_right
from tempfile import TemporaryDirectory

G,I,C,S='Record Goods Receipt','Record Invoice Receipt','Clear Invoice','Record Service Entry Sheet'
A,B,T,K='3-way match, invoice after GR','3-way match, invoice before GR','2-way match','Consignment'
excluded={'Cancel Goods Receipt','Cancel Invoice Receipt','Cancel Subsequent Invoice','Record Subsequent Invoice','Delete Purchase Order Item','Change Price','Change Quantity'}
def derive(kind,g,b):
    if kind=='Consignment':
        return K if (g,b)==('true','false') else '?'
    return {('true','true'):A,('true','false'):B,('false','false'):T}.get((g,b),'?')

def support(times,t):
    n,m=bisect_left(times,t),bisect_right(times,t)
    return n,m-n,len(times)-m

def audit(out):
    src=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
    db=sqlite3.connect(out/'audit.db')
    db.executescript("""
    create table case_quality(id text primary key,official,derived,gr,ir,clears,service,observed,scope,excluded_by);
    create table dq_issue(id,seq,issue,related_seq);
    create table candidate(id,seq,activity,gr_before,gr_tied,gr_after,ir_before,ir_tied,ir_after,status,ambiguous);
    create table provenance(id text primary key,first_row,n);
    create table roles(activity primary key,role,n);
    """)
    q=db.execute
    stats=defaultdict(Counter)
    fields=[]
    for table,head in zip(['items','events'],HEADERS):
        for col,key in zip(src.execute('pragma table_info('+table+')'),head.split('|')):
            fields.append(dict(table=table,column=col[1],type=col[2],csv=key,empty=0,leading_zero=0,scientific=0))
    def profile(row,start):
        for j,x in enumerate(row,start):
            f=fields[j]
            if not x:f['empty']+=1
            if x.startswith('0') and len(x)>1 and x.isdigit():f['leading_zero']+=1
            if ('E' in x or 'e' in x) and re.fullmatch(r'[+-]?[0-9.]+[Ee][+-]?\d+',x):f['scientific']+=1
    data={}
    with (DEFAULT/'items.csv').open(encoding='utf-8-sig',newline='') as file:
        it=csv.reader(file);check(next(it)==HEADERS[0].split('|'),'items')
        for r in it:
            profile(r,0)
            check(tuple(r)==src.execute('select * from items where case_id=?',(r[0],)).fetchone(),'item')
            kind,cat,g,b=r[8:12]
            data[r[0]]=cat,derive(kind,g,b)
            stats['cross']['|'.join((cat,g,b,kind))]+=1
    low=high=None
    users=set()
    pos=1
    with (DEFAULT/'events.csv').open(encoding='utf-8-sig',newline='') as file:
        it=csv.reader(file);check(next(it)==HEADERS[1].split('|'),'events')
        for key,group in groupby(it,lambda r:r[0]):
            rows=list(group)
            cat,d=data.pop(key)
            q('insert into provenance values(?,?,?)',(key,pos+1,len(rows)))
            pos+=len(rows)
            actual=src.execute('select * from events where case_id=? order by seq',(key,)).fetchall()
            check(actual==[(r[0],int(r[1]),*r[2:]) for r in rows],key)
            def issue(j,label,k=None):
                q('insert into dq_issue values(?,?,?,?)',(key,j,label,k))
            if cat!=d or d=='?':issue(0,'classification')
            times=defaultdict(list)
            exact={};content={};near={};modes=[[],[],[]]
            stamps=Counter()
            for r in rows:
                profile(r,16)
                _,seq,a,t,v,res,u=r
                j=int(seq)
                users.add(u)
                times[a].append(t);stamps[t]+=1
                stats['activity'][a]+=1
                stats['year'][t[:4]]+=1
                if t[:4]<'2017' or t[:4]>'2019':
                    issue(j,'year_'+t[:4]);stats['year_activity'][t[:4]+'|'+a]+=1
                if t[11:19]=='00:00:00':issue(j,'midnight')
                val=Decimal(v)
                check(val.is_finite(),key)
                low=min(low,val) if low is not None else val
                high=max(high,val) if high is not None else val
                stats['amount_sign']['negative' if val<0 else 'zero' if not val else 'positive']+=1
                modes[0].append(r)
                for mode,cache,sig,label in [(1,exact,tuple(r[2:]),'exact'),(2,content,(a,t,v),'content')]:
                    if sig in cache:issue(j,label,cache[sig])
                    else:cache[sig]=j;modes[mode].append(r)
                sig=(a,v,u)
                if sig in near:
                    k,prev=near[sig]
                    if t!=prev and (datetime.fromisoformat(t[:-1])-datetime.fromisoformat(prev[:-1])).total_seconds()<=60:issue(j,'near',k)
                near[sig]=(j,t)
                if j>1 and t==rows[j-2][3]:
                    stats['tie_pairs'][rows[j-2][2]+'|'+a]+=1
            stats['start'][rows[0][2]]+=1
            stats['clear_count'][len(times[C])]+=1
            stats['distinct_values'][len({r[4] for r in rows})]+=1
            if rows[0][3][:4]!=rows[-1][3][:4]:stats['case']['cross_year']+=1
            if max(stamps.values())>1:
                stats['case']['tied']+=1
                stats['tie_sizes'].update(n for n in stamps.values() if n>1)
            ng,ni,nc,ns=[len(times[k]) for k in (G,I,C,S)]
            observed=bool(ng) if cat==K else bool(ni and nc and (ng or cat==T))
            why=[a for a in sorted(excluded) if times[a]]
            for name,rr in zip(['raw','exact','strict'],modes):
                counts=Counter(r[2] for r in rr)
                z=stats[name];z['events']+=len(rr)
                simple=cat in (A,B) and not why and all(counts[x]==1 for x in (G,I,C))
                if simple:
                    gr,ir,cl=[times[x][0] for x in (G,I,C)]
                    z['simple']+=1
                    for metric,x,y in [('early_ir',ir,gr),('early_clear',cl,max(gr,ir))]:
                        z[metric+'_lt']+=int(x<y);z[metric+'_le']+=int(x<=y);z[metric+'_tie']+=int(x==y)
            reasons=why+[x+'='+('0' if not times[x] else 'many') for x in (G,I,C) if len(times[x])!=1]
            if cat in (K,T):reasons=['outside_three_way']
            scope='simple' if not reasons else 'other_observed' if observed else 'incomplete'
            stats['excluded_'+cat].update(reasons)
            q('insert into case_quality values(?,?,?,?,?,?,?,?,?,?)',(key,cat,d,ng,ni,nc,ns,observed,scope,'|'.join(reasons)))
            for r in rows:
                a,t=r[2:4]
                if a not in (I,C):continue
                g=support(times[G],t);i=support(times[I],t) if a==C else (0,0,0)
                required=([g] if cat!=T else [])+([i] if a==C else [])
                state=('consignment_review' if cat==K else 'reversal_review' if any(x.startswith('Cancel') for x in why)
                    else 'change_review' if why else 'missing' if any(not x[0]+x[1] for x in required)
                    else 'tie' if any(not x[0] for x in required) else 'not_required' if not required else 'prior')
                if a==I and cat==B and state=='missing':state='advance_allowed'
                if ns:state='service_'+state
                amb=any(sum(x)>1 for x in required) or ni>1 or nc>1
                q('insert into candidate values(?,?,?,?,?,?,?,?,?,?,?)',(key,int(r[1]),a,*g,*i,state,int(amb)))
    check(not data and pos==1595924,'totals')
    for a,n in stats['activity'].items():
        role={G:'GR',I:'IR',C:'CLEAR',S:'SERVICE','Vendor creates invoice':'ISSUE'}.get(a,a.split(':')[0] if ':' in a else a.split()[0])
        q('insert into roles values(?,?,?)',(a,role,n))
    db.executescript("""create index issues on dq_issue(id,seq);
    create index candidates on candidate(id,seq);
    create table digits(n integer primary key);
    with recursive x(j) as (select 1 union all select j+1 from x where j<(select max(n) from provenance)) insert into digits select j from x;
    create view event_keys as select id,numbers.n seq,id||':'||numbers.n raw_event_pk,first_row+numbers.n-1 source_row from provenance join digits numbers on numbers.n<=provenance.n;""")
    for f in fields:f['empty_rate']=f['empty']/(251734 if f['table']=='items' else 1595923)
    result=dict(stats)
    result.update(users=len(users),amount=[str(low),str(high)],fields=fields,
        funnel=list(q("select official,count(*),sum(observed),sum(scope='simple'),sum(scope='other_observed'),sum(scope='incomplete'),sum(service>0),sum(official!=derived) from case_quality group by 1")),
        issues=list(q('select issue,count(*),count(distinct id),min(id) from dq_issue group by issue')),
        support=list(q('select activity,status,count(*),sum(ambiguous) from candidate group by 1,2')))
    db.commit();db.close();src.close()
    (out/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    for name in ['funnel','issues','year','raw','exact','strict','users','amount']:print(name,result[name])
if __name__=='__main__':
    with TemporaryDirectory(dir=ROOT) as tmp:
        audit(__import__('pathlib').Path(tmp))
        for file in ('audit.db','audit.json'):os.replace(os.path.join(tmp,file),ROOT/file)

