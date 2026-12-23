from collections import defaultdict
from functools import lru_cache
from math import ceil
from contextlib import closing
from typing import Optional,List
from pydantic import BaseModel
from fastapi import HTTPException

class Metrics(BaseModel):
    lines:int
    documents:int
    simple:int
    early:int
    reversed_lines:int
    p50_hours:Optional[float]
    p90_hours:Optional[float]

class Vendor(Metrics):
    vendor:str

class Dashboard(BaseModel):
    totals:Metrics
    companies:List[str]
    vendors:List[Vendor]

def aggregate(rows):
    hours=sorted(r['hours'] for r in rows if r['hours'] is not None)
    def percentile(p):
        return round(hours[ceil(len(hours)*p)-1],2) if hours else None
    return dict(lines=len(rows),documents=len({r['doc'] for r in rows}),simple=len(hours),
                early=sum(r['early'] for r in rows),reversed_lines=sum(r['rev'] for r in rows),
                p50_hours=percentile(.5),p90_hours=percentile(.9))

def analytics(connect,path,version):
    @lru_cache(maxsize=1)
    def source():
        with closing(connect(path)) as db:
            if db.execute('select version from snapshot').fetchone()[0]!=version:
                raise HTTPException(503)
            rev={r[0] for r in db.execute("select distinct case_id from events where activity in ('Cancel Goods Receipt','Cancel Invoice Receipt')")}
            return [dict(r,rev=int(r['case_id'] in rev)) for r in db.execute("""
                select case_id,doc,vendor,company,category,early,
                case when simple then (julianday(cl)-julianday(ir))*24 end hours from items""")]
    @lru_cache(maxsize=25)
    def summarize(category,company):
        selected=[]
        groups=defaultdict(list)
        companies=set()
        for r in source():
            companies.add(r['company'])
            if (category is None or category==r['category']) and (company is None or company==r['company']):
                groups[r['vendor']].append(r)
                selected.append(r)
        results=[dict(vendor=k,**aggregate(rows)) for k,rows in groups.items()]
        return aggregate(selected),results,sorted(companies)
    return summarize
