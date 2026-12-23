"""Second review. All inputs read-only. Time comparisons use validated UTC text."""
import sqlite3,json,os
from collections import Counter,defaultdict
from itertools import groupby
from bisect import bisect_left,bisect_right
from datetime import datetime
from tempfile import TemporaryDirectory
from pathlib import Path
from audit import ROOT,G,I,C,S,A,B,T,K,check
X,Y='Cancel Goods Receipt','Cancel Invoice Receipt'
P='Create Purchase Order Item'
POL=('raw','exact','content')
def profile(values):
    n=len(set(values)-{''})
    return 'empty' if not n else 'constant' if n==1 else 'multiple'

def parts(rows,policy):
    groups=defaultdict(list)
    for r in rows:
        groups[r[0] if policy=='raw' else r[1:] if policy=='exact' else r[1:4]].append(r)
    return list(groups.values())

def counts(times,t):
    p=bisect_left(times,t)
    return p,bisect_right(times,t)-p

def bounds(n,c):
    return max(0,n-c),n

def evaluate(rows,cat,kind):
    # Matching receives only seq, activity and timestamp within a single case.
    times=defaultdict(list)
    for j,a,t in rows:times[a].append(t)
    rec=S if kind=='Service' and times[S] else G
    for j,a,t in rows:
        if a not in (I,C):continue
        g,h=counts(times[rec],t)
        i,k=counts(times[I],t) if a==C else (0,0)
        x=bisect_right(times[X],t)
        y=bisect_right(times[Y],t)
        needs=[] if cat in (K,T) else [(g,h)]
        if a==C and cat!=K:needs.append((i,k))
        state=('OUTSIDE' if cat==K else 'NA' if not needs else
               'ADVANCE' if a==I and cat==B and not g+h else
               'NONE' if any(p+q==0 for p,q in needs) else
               'TIED' if any(p==0 for p,q in needs) else
               'MULTI' if any(p>1 for p,q in needs) else 'SINGLE')
        yield (j,a,rec,g,h,i,k,state,max(0,g-x),max(0,i-y),int(bool(x or y)))

def scenario(rows,method):
    pool=[];result=[]
    for j,a,t in sorted(rows,key=lambda r:(r[2],r[0])):
        if a==I:pool.append((t,j))
        if a==C:
            n=bisect_left(pool,(t,))
            if not n:continue
            idx=0 if method=='FIFO' else n-1
            if method=='nearest':idx=bisect_left(pool,(pool[idx][0],))
            u,b=pool.pop(idx)
            result.append((j,b,int((datetime.fromisoformat(t[:-1])-datetime.fromisoformat(u[:-1])).total_seconds())))
    return result

def run(path):
    src=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
    db=sqlite3.connect(path/'review.db')
    q=db.execute
    db.executescript("""
    pragma journal_mode=off;
    create table method_registry(policy_id primary key,signature,window_seconds,version);
    insert into method_registry values ('raw','case,seq',0,1),('exact','case,activity,time,value,resource,user',0,1),('content','case,activity,time,value',0,1),('near','case,activity,value,user',60,1);
    create table cluster(policy,id,first_seq,activity,n,members);
    create table near_pair(id,seq,prev);
    create table value_profile(id text primary key,doc,company,kind,category,has_ses,cnw,n_values,series,roles,n_events);
    create table support(policy,id,seq,activity,receipt,prior_gr,tied_gr,prior_ir,tied_ir,state,gr_lower,ir_lower,reversal_state);
    create table reversal_state(policy,id,gr_min,gr_max,ir_min,ir_max,cancel_gr,cancel_ir,reregister,flags);
    create table scenario_assignment(policy_id,method,id,clear_seq,ir_seq,seconds);
    """)
    stats=defaultdict(Counter)
    items={r[0]:r[1:] for r in src.execute('select case_id,doc,company,item_type,category from items')}
    for key,grp in groupby(src.execute('select * from events order by case_id,seq'),lambda r:r[0]):
        doc,company,kind,cat=items.pop(key)
        rows=[r[1:] for r in grp]
        vals=[r[3] for r in rows]
        acts=Counter(r[1] for r in rows)
        tag=profile(vals)
        stats['cnw_'+kind][tag]+=1
        stats['cnw_all'][tag]+=1
        if acts[S]:stats['cnw_SES'][tag]+=1
        if acts[G]>=2:stats['cnw_multi_GR'][tag]+=1
        if acts[G]==12:stats['cnw_12_GR'][tag]+=1
        q('insert into value_profile values(?,?,?,?,?,?,?,?,?,?,?)',(key,doc,company,kind,cat,int(bool(acts[S])),tag,len(set(vals)),json.dumps(vals) if tag=='multiple' else vals[0],json.dumps({a:acts[a] for a in (P,G,I,C,S)}),len(rows)))
        prev={}
        for j,a,t,v,res,u in rows:
            sig=a,v,u
            if sig in prev:
                b,old=prev[sig]
                if t>old and (datetime.fromisoformat(t[:-1])-datetime.fromisoformat(old[:-1])).total_seconds()<=60:
                    q('insert into near_pair values(?,?,?)',(key,j,b));stats['near'][a]+=1
            prev[sig]=(j,t)
        for pol in POL:
            z=stats[pol]; groups=parts(rows,pol)
            seq=[g[0][:3] for g in groups]
            z['events']+=len(seq)
            dup=ses=False
            for group in groups:
                if len(group)<2:continue
                dup=True
                j,a=group[0][:2]
                q('insert into cluster values(?,?,?,?,?,?)',(pol,key,j,a,len(group),json.dumps([r[0] for r in group])))
                stats[pol+'_sizes'][len(group)]+=1
                z['clusters']+=1;z['extra']+=len(group)-1
                if a==S:
                    ses=True;z['ses_clusters']+=1;z['ses_extra']+=len(group)-1
                    stats[pol+'_ses_sizes'][len(group)]+=1
            z['dup_cases']+=dup;z['ses_cases']+=ses
            aa=Counter(a for j,a,t in seq)
            multi=max(aa[G],aa[I],aa[C])>1
            z['multi_cases']+=multi
            if acts[S]:z['ses_multi_cases']+=multi
            z['all_multi_clears']+=aa[C]*multi
            z['hint_clears']+=aa[C]*(aa[I]>1 or aa[C]>1 or (cat!=T and aa[G]>1))
            flags={a:n for a,n in aa.items() if a.startswith(('Cancel','Change','Delete','Reactivate','Record Subsequent','Remove Payment','Set Payment'))}
            rereg=any(any(a==post and t>u for j,a,t in seq) for b,c,u in seq if c in (X,Y) for post in [G if c==X else I])
            z['cancel_cases']+=bool(aa[X]+aa[Y]);z['reregister']+=rereg
            q('insert into reversal_state values(?,?,?,?,?,?,?,?,?,?)',(pol,key,*bounds(aa[G],aa[X]),*bounds(aa[I],aa[Y]),aa[X],aa[Y],int(rereg),json.dumps(flags)))
            for row in evaluate(seq,cat,kind):
                q('insert into support values(?,?,?,?,?,?,?,?,?,?,?,?,?)',(pol,key,*row))
                stats[pol+'_'+row[1]][row[7]]+=1
                if row[1]==C:stats[pol+'_clear_hist'][f'{row[3]},{row[5]}']+=1
            if pol=='exact' and cat!=K and aa[I] and aa[C] and not aa[X]+aa[Y]:
                first=None
                for method in ('FIFO','LIFO','nearest'):
                    pairs=scenario(seq,method)
                    if first is None:first=dict((j,b) for j,b,s in pairs)
                    for j,b,s in pairs:
                        q('insert into scenario_assignment values(?,?,?,?,?,?)',(pol,method,key,j,b,s))
                        stats[method]['assigned']+=1;stats[method]['different_fifo']+=first[j]!=b
                        stats[method]['seconds']+=s
    check(not items,'missing cases')
    db.executescript("""
    create index support_idx on support(policy,id,seq);
    create index rev_idx on reversal_state(policy,id);
    create index cluster_idx on cluster(policy,id);
    create view line_profile as
    select v.*,r.reregister,r.cancel_gr+r.cancel_ir cancellations,
    exists(select 1 from support s where s.policy='exact' and s.id=v.id and s.state='NONE') gap
    from value_profile v join reversal_state r on r.id=v.id and r.policy='exact';
    create table document_profile as
    select doc,company,count(*) lines,sum(n_events) events,sum(gap) gaps,sum(cancellations) cancellations,
    sum(reregister) reentries,avg(gap) gap_share,'VALUE_CHECK_UNAVAILABLE' value_state
    from line_profile group by doc,company;
    create view peer as select *,percent_rank() over(partition by company,case when lines=1 then 1 when lines<=5 then 2 else 3 end order by gap_share) gap_rank from document_profile;
    """)
    for name,sql in {
    'docs':'select count(*),sum(lines),sum(events),sum(gaps>0) from document_profile',
    'service':"select kind,count(*),sum(json_extract(roles,'$.\"Record Goods Receipt\"')>0) from value_profile where has_ses group by kind",
    'sample':'select id,seq,state from support where policy="exact" and activity="Clear Invoice" and state="NONE" limit 5'
    }.items():stats[name]=list(q(sql))
    check(stats['docs'][0][:3]==(76349,251734,1595923),'docs')
    check(sum(stats['near'].values())==26934 and stats['exact']['extra']==132748 and stats['content']['extra']==132906,'duplicates')
    db.commit();db.close();src.close()
    (path/'review.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    for k in ['raw','exact','content','cnw_all','cnw_multi_GR','cnw_12_GR','cnw_SES','exact_Clear Invoice','exact_Record Invoice Receipt','FIFO','LIFO','nearest','docs','service']:print(k,stats[k])
if __name__=='__main__':
    with TemporaryDirectory(dir=ROOT) as tmp:
        run(Path(tmp))
        for file in ('review.db','review.json'):os.replace(Path(tmp)/file,ROOT/file)

