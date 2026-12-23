import unittest,tempfile,sqlite3,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from snapshot import build
from api import make_app,connect,ROOT,prefix

A='3-way match, invoice after GR'
B='3-way match, invoice before GR'
T='2-way match'
K='Consignment'
class Fixture(unittest.TestCase):
    def test_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); db=sqlite3.connect(root/'flow.db')
            db.executescript((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))
            for j in range(2):
                key='01_00'+str(j)
                db.execute('insert into items(case_id,doc,item,category,item_type) values(?,?,?,?,?)',(key,'01','00'+str(j),T,'Limit'))
                db.execute("insert into events(case_id,seq,activity,ts) values(?,1,'A','2018-01-01T00:00:00.000Z')",(key,))
            db.executescript((ROOT/'cycles.sql').read_text(encoding='utf-8-sig'));db.close()
            (root/'discovery.json').write_text(json.dumps({T:dict(cases=2,graphs=dict(raw0=dict(nodes={'A':[2,2,2,2]})))}))
            from dfg import rank
            from collections import Counter
            content=json.loads((root/'discovery.json').read_text())
            content[T]['definitions']={'raw':{'raw':rank(Counter(dict(a=9,b=8,c=7,d=6,e=2,f=2)))}}
            (root/'discovery.json').write_text(json.dumps(content))
            build(root)
            with TestClient(make_app(root/'api.db')) as c:
                self.assertEqual(len(c.get(prefix+'/documents/01').json()['data']),2)
                r=c.get(prefix+'/items/01_000/events').json()['data']
                self.assertEqual([x['case_id'] for x in r],['01_000'])
                self.assertIs(r[0]['tied'],False)
                v=c.get(prefix+'/variants',params={'category':T}).json()
                self.assertEqual((v['data']['fixed5'],v['data']['including_ties']),(32,34))
                self.assertEqual(v['meta']['filters']['definition'],'raw')
                with sqlite3.connect(root/'api.db') as change:
                    change.execute("update snapshot set version='other'")
                change.close()
                for endpoint in ['meta','health','items','items/01_000','items/01_000/events','documents','documents/01','early','variants','cycles','dfg']:
                    self.assertEqual(c.get(prefix+'/'+endpoint).status_code,503)
            conn=connect(root/'api.db')
            with self.assertRaises(sqlite3.OperationalError):conn.execute('create table extra(a)')
            conn.close()

@unittest.skipUnless((ROOT/'api.db').exists(),'full snapshot required')
class Live(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c=TestClient(make_app(ROOT/'api.db'))
    def get(self,url,**params):
        r=self.c.get(prefix+'/'+url,params=params)
        self.assertEqual(r.status_code,200,r.text[:200]);return r.json()
    def test_http(self):
        self.assertEqual(self.get('meta')['data']['items'],251734)
        self.assertEqual(self.c.head(prefix+'/meta').content,b'')
        self.assertEqual(self.c.post(prefix+'/items').status_code,405)
        self.assertEqual(self.c.get(prefix+'/items/missing').status_code,404)
        for arg in ['unknown=1','sort=1','category=bad','order=bad','page=0','page_size=101','page_size=0','page=1&page=2']:
            self.assertEqual(self.c.get(prefix+'/items?'+arg).status_code,422)
    def test_lists(self):
        for cat,n in [(A,15182),(B,221010),(K,14498),(T,1044),([K,T],15542)]:
            self.assertEqual(self.get('items',category=cat)['meta']['total'],n)
        for f,n in [({'has_ses':True},5604),({'has_ses':False},9578),({'is_service':True},5838),({'has_ses':False,'is_service':True},234)]:
            self.assertEqual(self.get('items',category=A,**f)['meta']['total'],n)
        for q in ['%', '_',"'","无匹配"]:self.assertEqual(self.get('items',q=q)['data'],[])
        self.assertFalse(self.get('items',page=999999)['meta']['has_next'])
        self.assertEqual(len({x['case_id'] for p in [1,2] for x in self.get('items',page=p)['data']}),100)
        self.assertEqual(self.get('documents')['meta']['total'],76349)
        key=self.get('items',sort='event_count',order='desc',page_size=1)['data'][0]['case_id']
        self.assertEqual(self.get('items/'+key+'/events')['meta']['total'],990)
    def test_split(self):
        from collections import Counter
        for cat in [A,B,T,K]:
            for p in ['raw','exact']:
                for mode in ['seq','strict']:
                    groups=[]
                    for scope in ['all','ses','non_ses']:
                        r=self.get('dfg',category=cat,scope=scope,time_mode=mode,policy=p)
                        self.assertEqual(r['meta']['available'],scope!='ses' or cat==A)
                        cnt=Counter()
                        for e in r['data']['edges']:
                            self.assertEqual('transition_count' in e,mode=='seq')
                            for k,v in e.items():
                                if k.endswith('_count'):cnt[e['a'],e['b'],k]=v
                        for e in r['data']['nodes']:
                            for k,v in e.items():
                                if k.endswith('_count'):cnt[e['activity'],k]=v
                        groups.append(cnt)
                    self.assertEqual(+groups[0],groups[1]+groups[2])
    def test_metrics(self):
        for cat in [T,K]:self.assertFalse(self.get('cycles',category=cat)['meta']['available'])
        self.assertFalse(self.get('cycles',category=B,cohort='ses')['meta']['available'])
        self.assertEqual(self.get('cycles',category=A)['data']['quality']['simple'],6066)
        self.assertEqual(self.get('variants',category=B)['data']['fixed5'],106752)
        self.assertEqual(len(self.get('early')['data']),16)
    def test_parallel(self):
        with ThreadPoolExecutor(20) as pool:
            self.assertEqual(len(set(pool.map(lambda i:self.get('items',page=i+1)['meta']['dataset_version'],range(20)))),1)

    def test_contract(self):
        spec=self.c.get('/openapi.json').json()
        for op in spec['paths'].values():
            self.assertIn('$ref',op['get']['responses']['200']['content']['application/json']['schema'])
        self.assertIn('badkey',self.c.get(prefix+'/items?badkey=1').json()['error']['message'])
        self.assertIsInstance(self.get('items')['data'][0]['has_ses'],bool)
        for origin,expected in [('http://localhost:5173',200),('http://example.org',400)]:
            r=self.c.options(prefix+'/meta',headers={'origin':origin,'access-control-request-method':'GET'})
            self.assertEqual(r.status_code,expected)
            self.assertEqual(r.headers.get('access-control-allow-origin'),origin if expected==200 else None)
    def test_injected_failure(self):
        from unittest.mock import patch
        with patch('api.connect',side_effect=RuntimeError('private-path')):
            r=self.c.get(prefix+'/items')
            self.assertEqual(r.status_code,500)
            self.assertNotIn('private-path',r.text)
            self.assertTrue(r.json()['error']['trace_id'])
    def test_all_counts(self):
        from contextlib import closing
        with closing(connect(ROOT/'api.db')) as db:
            self.assertEqual(db.execute('select sum(event_count) from items').fetchone()[0],1595923)
            self.assertIsNone(db.execute('select 1 from items i where event_count!=(select count(*) from events where case_id=i.case_id) limit 1').fetchone())
            self.assertEqual(db.execute('select min(lines)>0 from documents').fetchone()[0],1)
            self.assertIn('category_key',str(tuple(db.execute('explain query plan select * from items where category=? order by case_id limit 50',(A,)).fetchone())))


class EmptyDocument(unittest.TestCase):
    def test_empty_document(self):
        from snapshot import validate_documents
        from contextlib import closing
        with closing(sqlite3.connect(':memory:')) as db:
            db.executescript("create table items(doc);create table documents(doc,lines);insert into documents values ('01',0);")
            with self.assertRaises(ValueError):validate_documents(db)

class Revalidation(unittest.TestCase):
    @unittest.skipUnless((ROOT/'api.db').exists(),'snapshot required')
    def test_etag(self):
        with TestClient(make_app(ROOT/'api.db')) as client:
            p=prefix+'/items?page=1'
            response=client.get(p)
            headers={'If-None-Match':response.headers['etag']}
            cached=client.get(p,headers=headers)
            self.assertEqual((cached.status_code,cached.content),(304,b''))
            self.assertEqual(client.head(p,headers=headers).status_code,304)
            self.assertEqual(client.get(prefix+'/items?page=2',headers=headers).status_code,200)
            self.assertEqual(client.get(prefix+'/items?page=0',headers=headers).status_code,422)
            self.assertIn('snapshot_modified_utc',client.get(prefix+'/meta').json()['data'])
