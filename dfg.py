from discovery import *
from audit import G,I,C,S
from itertools import product

def validate(rows):
    for j,r in enumerate(rows,1):
        if r[0]!=rows[0][0] or r[1]!=j:raise ValueError("case/seq")

def links(rows,strict):
    if rows and any(r[0]!=rows[0][0] for r in rows):raise ValueError('cross case')
    if not strict:
        for a,b in zip(rows,rows[1:]):yield a[2],b[2],a[3]==b[3]
    else:
        prev=set()
        for _,group in groupby(rows,key=lambda r:r[3]):
            cur={r[2] for r in group}
            for a,b in product(prev,cur):yield a,b,False
            prev=cur

def rank(counts):
    freq=Counter(counts.values())
    out=[];n=0;total=0
    for size in sorted(freq,reverse=True):
        if n>=20:break
        k=freq[size]
        out.append([n+1,k,size])
        if n<5:
            fixed=total+min(k,5-n)*size
            high=total+size*k
            effective=n+k
        total+=size*k;n+=k
    return dict(count=len(counts),ranks=out,fixed5=fixed,including_ties=high,effective=effective)

def empty():
    return defaultdict(Counter)
def extend(data):
    db=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
    info={r[0]:r[1:] for r in db.execute('select case_id,i.category,item_type,gr,ir,cl from items i left join cycles using(case_id)')}
    graphs=defaultdict(empty);variants=defaultdict(Counter);quality=defaultdict(Counter)
    durations=defaultdict(lambda:[[],[],[],[]]);early=[]
    for key,it in groupby(db.execute('select * from events order by case_id,seq'),lambda r:r[0]):
        rows=list(it);validate(rows)
        cat,kind,g,i,c=info.pop(key)
        acts=Counter(r[2] for r in rows)
        q=quality[cat];q['no_clear']+=not acts[C];q['excluded']+=not g
        q['service']+=kind=='Service';q['ses']+=bool(acts[S])
        q['service_with_ses']+=kind=='Service' and bool(acts[S])
        q['simple']+=bool(g)
        q['simple_service_with_ses']+=bool(g and kind=='Service' and acts[S])
        if g:
            sub='ses' if acts[S] else 'non_ses'
            if c<max(g,i):data[cat].setdefault('early',[]).append([key,g,i,c,c<i,c<g])
            if c<max(g,i):early.append([key,c<i,c<g])
            g,i,c=[datetime.fromisoformat(t[:-1]) for t in (g,i,c)]
            for arr,delta in zip(durations[cat,sub],(i-g,c-i,c-g,g-i)):
                arr.append(delta.total_seconds()/3600)
        for pol in ('raw','exact'):
            if pol=='exact':
                seen=set()
                rows=[r for r in rows if r[2:] not in seen and not seen.add(r[2:])]
            p,b=paths([(r[2],r[3]) for r in rows])
            for name,path in zip(('raw','block','flat'),(p,b,tuple(a for block in b for a in block))):
                variants[cat,pol,name][path]+=1
            for strict in (False,True):
                for scope in ('all','ses' if acts[S] else 'non_ses'):
                    m=graphs[cat,pol,strict,scope]
                    nodes=Counter(r[2] for r in rows)
                    m['nodes'].update(nodes);m['coverage'].update(nodes.keys())
                    for side,r in [('start',rows[0]),('end',rows[-1])]:
                        m[side].update({x[2] for x in rows if x[3]==r[3]} if strict else [r[2]])
                    edges=set()
                    for a,z,t in links(rows,strict):
                        m['count'][a,z]+=1;m['ties'][a,z]+=t;edges.add((a,z))
                    m['cases'].update(edges)
    for cat,d in data.items():
        d['quality']=quality[cat];d['cohorts']={};d['graphs']={};d['definitions']={}
        for sub in ('ses','non_ses'):
            if (cat,sub) in durations:
                d['cohorts'][sub]=[stats(x)+[sum(t<0 for t in x),round(min(x),2)] for x in durations[cat,sub]]
        for pol in ('raw','exact'):
            d['definitions'][pol]={k:rank(variants[cat,pol,k]) for k in ('raw','block','flat')}
            for strict in (False,True):
                for scope in ('all','ses','non_ses'):
                    m=graphs[cat,pol,strict,scope]
                    edges=[dict(a=a,b=b,transition_count=n,case_count=m['cases'][a,b],tie_count=m['ties'][a,b],self_loop_count=n if a==b else 0) for (a,b),n in sorted(m['count'].items(),key=lambda x:(-x[1],x[0]))]
                    if strict:
                        for e in edges:e['possible_pair_count']=e.pop('transition_count')
                    target=d['graphs'] if scope=='all' else d.setdefault('split',{}).setdefault(scope,{})
                    target[pol+str(int(strict))]=dict(policy_id=pol,edges=edges,nodes={a:[n,m['coverage'][a],m['start'][a],m['end'][a]] for a,n in m['nodes'].items()})
        print(cat,d['quality'],[sum(e['transition_count'] for e in d['graphs'][p]['edges']) for p in ('raw0','exact0')],flush=True)
    db.close()
    return early

if __name__=='__main__':
    data=mine()
    early=extend(data)
    text=json.dumps(data)
    (ROOT/'early.json').write_text(json.dumps(early))
    (ROOT/'discovery.json').write_text(text)
    (ROOT/'ProcureFlow.html').write_text((ROOT/'view.html').read_text(encoding='utf-8-sig').replace('__DATA__',text),encoding='utf8')

