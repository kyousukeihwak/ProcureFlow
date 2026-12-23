from pathlib import Path
from contextlib import closing
from tempfile import TemporaryDirectory
import sqlite3
from pydantic import BaseModel
from typing import List,Dict,Optional

class Evidence(BaseModel):
    case_id:str
    seq:int
    activity:str
    ts:str
    related_seq:Optional[int]
class Report(BaseModel):
    totals:Dict[str,List[int]]
    rows:List[Evidence]

def issues(rows):
    last=None
    seen={}
    for key,j,a,t,v,r,u in rows:
        if key!=last:
            seen={}
            prev=None
            last=key
        sig=(a,t,v,r,u)
        if sig in seen:yield 'exact',key,j,a,t,seen[sig]
        else:seen[sig]=j
        if t==prev:yield 'tie',key,j,a,t,j-1
        if not '2017'<=t[:4]<='2019':yield 'year',key,j,a,t,None
        if t[11:19]=='00:00:00':yield 'midnight',key,j,a,t,None
        prev=t

def build(root):
    with TemporaryDirectory(dir=root) as folder:
        tmp=Path(folder)/'quality.db'
        with closing(sqlite3.connect((root/'api.db').as_uri()+'?mode=ro',uri=True)) as src, closing(sqlite3.connect(tmp)) as dst:
            dst.execute('create table version(id)')
            dst.execute('insert into version values(?)',src.execute('select version from snapshot').fetchone())
            dst.execute('create table issues(kind,case_id,seq,activity,ts,related_seq,primary key(kind,case_id,seq)) without rowid')
            dst.executemany('insert into issues values(?,?,?,?,?,?)',issues(src.execute('select case_id,seq,activity,ts,amount_raw,resource,user_id from events order by case_id,seq')))
            dst.execute('create table totals as select kind,count(*) n,count(distinct case_id) cases from issues group by kind')
            dst.commit()
            print(dst.execute('select * from totals').fetchall())
        tmp.replace(root/'quality.db')

if __name__=='__main__':build(Path(__file__).resolve().parent)
