import unittest
from api import ROOT,make_app,connect
from fastapi.testclient import TestClient
from contextlib import closing
from suppliers import aggregate
class Tests(unittest.TestCase):
    def test_rank(self):
        r=aggregate([dict(hours=x,doc='1',early=0,rev=0) for x in [-3,2,7,12,None]])
        self.assertEqual((r['simple'],r['documents'],r['p50_hours'],r['p90_hours']),(4,1,2,12))
    @unittest.skipUnless((ROOT/'api.db').exists(),'requires snapshot')
    def test_totals(self):
        c=TestClient(make_app(ROOT/'api.db'))
        def get(**p):
            r=c.get('/api/v1/suppliers',params=p)
            self.assertEqual(r.status_code,200)
            return r.json()
        x=get()
        print(x['data']['totals'],x['meta']['total'])
        t=x['data']['totals']
        self.assertEqual((t['lines'],t['documents'],t['simple'],t['early'],t['reversed_lines'],x['meta']['total']),(251734,76349,151360,16,7939,1975))
        self.assertIsNone(get(category='Consignment')['data']['totals']['p90_hours'])
        self.assertEqual(get(company='missing')['meta']['total'],0)
        self.assertEqual(get(page=10000)['data']['vendors'],[])
        with closing(connect(ROOT/'api.db')) as db:
            for company in x['data']['companies']:
                v=get(company=company,category='3-way match, invoice after GR')['data']['totals']
                self.assertEqual(v['lines'],db.execute("select count(*) from items where company=? and category='3-way match, invoice after GR'",(company,)).fetchone()[0])
