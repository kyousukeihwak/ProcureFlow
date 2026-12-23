from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path
from datetime import datetime
from math import ceil
import json,sqlite3
ROOT=Path(__file__).resolve().parent

def paths(rows):
    return tuple(a for a,t in rows),tuple(tuple(sorted(a for a,t in group)) for _,group in groupby(rows,key=lambda r:r[1]))

def stats(x):
    if not x:return None
    x=sorted(x)
    return [len(x),round(sum(x)/len(x),2),*[round(x[ceil(p*len(x))-1],2) for p in (.5,.9,.95)]]

def mine():
    db=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
    cats=dict(db.execute('select case_id,category from items'))
    result={}
    variants=defaultdict(Counter); tied=defaultdict(Counter)
    edges=defaultdict(lambda:defaultdict(list)); samples={}
    cycles=defaultdict(lambda:[[],[],[]])
    for cat,g,i,c in db.execute('select category,gr,ir,cl from cycles'):
        g,i,c=[datetime.fromisoformat(x[:-1]) for x in (g,i,c)]
        for arr,delta in zip(cycles[cat],(i-g,c-i,c-g)):arr.append(delta.total_seconds()/3600)
    for key,it in groupby(db.execute('select case_id,activity,ts from events order by case_id,seq'),lambda r:r[0]):
        cat=cats.pop(key)
        rows=[(a,t) for _,a,t in it]
        p,b=paths(rows)
        variants[cat][p]+=1;tied[cat][b]+=1
        samples.setdefault((cat,p),key)
        for (a,t),(z,u) in zip(rows,rows[1:]):
            edges[cat][a,z].append((datetime.fromisoformat(u[:-1])-datetime.fromisoformat(t[:-1])).total_seconds()/3600)
    for cat,counts in variants.items():
        top=[]
        for p,n in counts.most_common(20):
            key=samples[cat,p]
            top.append([p,n,key,[r[0] for r in db.execute('select ts from events where case_id=? order by seq',(key,))]])
        result[cat]=dict(cases=sum(counts.values()),variants=len(counts),groups=len(tied[cat]),top=top,
            edges=[[a,b,*stats(hours),hours.count(0)] for (a,b),hours in sorted(edges[cat].items(),key=lambda r:-len(r[1]))],
            cycles=[stats(x) for x in cycles[cat]])
    db.close()
    if cats or sum(e[2] for d in result.values() for e in d['edges'])!=1595923-251734:raise ValueError('coverage')
    return result

if __name__=='__main__':
    import runpy
    runpy.run_module('dfg',run_name='__main__')
