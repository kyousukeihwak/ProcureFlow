import csv, sqlite3, json, hashlib, sys, tempfile
from pathlib import Path
from contextlib import closing

ROOT = Path(__file__).resolve().parent
DEFAULT = ROOT.parents[2] / 'new-chat-3/outputs/BPI2019'
HEADERS = [
    'case_id|Purchasing Document|Item|Company|Vendor|Name|Document Type|Purch. Doc. Category name|Item Type|Item Category|Goods Receipt|GR-Based Inv. Verif.|Spend area text|Sub spend area text|Spend classification text|Source',
    'case_id|seq|concept:name|time:timestamp|Cumulative net worth (EUR)|org:resource|User'
]

def check(ok, label):
    if not ok:
        raise ValueError(label)

def build(src, db):
    ref = json.loads((src/'counts.json').read_text(encoding='utf8'))
    meta = json.loads((src/'4tu-metadata.json').read_text(encoding='utf8'))['files'][0]
    raw = src/ref['source']
    h = hashlib.md5()
    with raw.open('rb') as f:
        for chunk in iter(lambda:f.read(1048576), b''):
            h.update(chunk)
    check(raw.stat().st_size == meta['size'] and h.hexdigest() == meta['computed_md5'] == ref['md5'], 'XES')
    q = db.execute
    db.executescript((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))
    result = {'xes_md5':h.hexdigest()}
    for name, header in zip(['items','events'], HEADERS):
        with (src/(name+'.csv')).open(encoding='utf-8-sig', newline='') as f:
            rows = csv.reader(f)
            cols = header.split('|')
            check(next(rows)==cols, name+' header')
            db.executemany('insert into '+name+' values ('+','.join('?'*len(cols))+')', rows)
            fields = [r[1] for r in q('pragma table_info('+name+')')]
            result[name+'_blank'] = dict(zip(fields,q('select '+','.join("sum("+k+"='')" for k in fields)+' from '+name).fetchone()))
        print(name, 'loaded',flush=True)
    for key, sql in {
        'documents':'select count(distinct doc) from items',
        'cases':'select count(*) from items',
        'events':'select count(*) from events',
        'categories':'select category,count(*) from items group by category',
        'activities':'select activity,count(*) from events group by activity'
    }.items():
        result[key] = dict(q(sql)) if isinstance(ref[key],dict) else q(sql).fetchone()[0]
        check(result[key]==ref[key], key)
    result['flags']=list(q('select category,gr_required,gr_based,count(*) from items group by 1,2,3'))
    check(sorted(result['flags'])==sorted(map(tuple,ref['category_flags'])), 'flags')
    result['bad_tracks']=q("""select count(*) from (
        select i.case_id from items i left join events e using(case_id)
        group by i.case_id having count(seq)=0 or min(seq)!=1 or max(seq)!=count(seq))""").fetchone()[0]
    check(not result['bad_tracks'], 'sequence')
    result['time_quality']=q("""select min(ts),max(ts),sum(ts=prev),sum(ts<prev)
        from (select ts,lag(ts) over(partition by case_id order by seq) prev from events)""").fetchone()
    db.executescript((ROOT/'cycles.sql').read_text(encoding='utf-8-sig'))
    result['cycles']=list(q("""select category,count(*),sum(ir<gr),sum(cl<max(ir,gr)),
        sum(ir<gr and cl<max(ir,gr)) from cycles group by category"""))
    with (src/'simple_cycles.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=csv.reader(f)
        next(rows)
        db.execute('create temp table baseline(id text primary key,cat,g,i,c)')
        db.executemany('insert into baseline values(?,?,?,?,?)',(r[:5] for r in rows))
        check(q('select count(*) from baseline').fetchone()==q('select count(*) from cycles').fetchone()
              and not q('select * from cycles except select * from baseline limit 1').fetchone(), 'baseline')
    q('analyze')
    db.commit()
    return result

if __name__=='__main__':
    src = Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        path=Path(temp)/'flow.db'
        with closing(sqlite3.connect(path)) as db:
            report=build(src,db)
        path.replace(ROOT/'flow.db')
        (ROOT/'quality.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        print(report['time_quality'],report['cycles'])
