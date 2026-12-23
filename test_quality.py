import unittest
from quality_index import issues
from api import ROOT,make_app
from fastapi.testclient import TestClient

class Quality(unittest.TestCase):
    def test_isolation(self):
        rows=[(k,j,'A','2018-01-01T12:00:00.000Z','4','r','u') for k,j in [('a',1),('a',2),('b',1)]]
        self.assertEqual([(r[0],r[1],r[5]) for r in issues(rows)],[('exact','a',1),('tie','a',1)])
    @unittest.skipUnless((ROOT/'quality.db').exists(),'needs quality snapshot')
    def test_api_quality(self):
        c=TestClient(make_app(ROOT/'api.db'))
        for k,n in [('exact',132748),('tie',233463),('year',97),('midnight',172)]:
            x=c.get('/api/v1/quality',params=dict(kind=k)).json()
            self.assertEqual(x['meta']['total'],n)
            for e in x['data']['rows'][:2]:
                events=c.get('/api/v1/items/'+e['case_id']+'/events').json()['data']
                self.assertEqual(events[e['seq']-1]['ts'],e['ts'])
        self.assertEqual(c.get('/api/v1/quality?kind=unknown').status_code,422)
