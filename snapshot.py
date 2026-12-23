from pathlib import Path
import sqlite3,json,uuid,tempfile
from contextlib import closing
ROOT=Path(__file__).resolve().parent

def validate_documents(db):
    if db.execute("select 1 from documents d where d.lines<1 or not exists(select 1 from items i where i.doc=d.doc) limit 1").fetchone():
        raise ValueError("document has no items")

def build(root=ROOT):
    source=(root/'flow.db').as_uri()+'?mode=ro'
    data=json.loads((root/'discovery.json').read_text(encoding='utf8'))
    with tempfile.TemporaryDirectory(dir=root) as folder:
        path=Path(folder)/'api.db'
        with closing(sqlite3.connect(path.as_uri(),uri=True)) as db:
            db.execute('attach database ? as src',(source,))
            db.executescript("""
            create table events as select * from src.events;
            create unique index timeline on events(case_id,seq);
            create table items as
            with a as (select case_id,count(*) event_count,max(activity='Record Service Entry Sheet') has_ses from events group by case_id)
            select i.*,a.event_count,a.has_ses,i.item_type='Service' is_service,
            c.gr,c.ir,c.cl,c.case_id is not null simple,coalesce(c.cl<max(c.gr,c.ir),0) early
            from src.items i join a using(case_id) left join src.cycles c using(case_id);
            create unique index case_key on items(case_id);
            create index category_key on items(category,case_id);
            create index doc_key on items(doc,item);
            create table documents as select doc,count(*) lines,sum(is_service) service,sum(has_ses) ses,
            sum(simple) simple,sum(early) early from items group by doc;
            create unique index docs_key on documents(doc);
            create table snapshot(version,summary,graphs);
            """)
            validate_documents(db)
            counts=dict(db.execute('select category,count(*) from items group by category'))
            totals={k:db.execute('select count(*) from '+k).fetchone()[0] for k in ('items','events','documents')}
            if counts!={k:v['cases'] for k,v in data.items()} or totals['items']!=db.execute('select count(*) from src.items').fetchone()[0]:
                raise ValueError('inconsistent categories')
            for cat,d in data.items():
                if sum(n[0] for n in d['graphs']['raw0']['nodes'].values())!=db.execute('select sum(event_count) from items where category=?',(cat,)).fetchone()[0]:
                    raise ValueError(cat)
            db.execute('insert into snapshot values(?,?,?)',(uuid.uuid4().hex,json.dumps(dict(totals,categories=counts)),json.dumps(data)))
            db.commit()
        path.replace(root/'api.db')
        print(totals)
if __name__=='__main__':build()


