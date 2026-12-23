import unittest
from api import ROOT,connect,make_app
from risk import RULES,detect
from fastapi.testclient import TestClient
from contextlib import closing

class RiskTests(unittest.TestCase):
    def test_scope(self):
        def e(k,t,j):return dict(case_id=k,activity='Change Price',doc='A',ts=t,seq=j)
        rows=[e('A1','1',1),e('A1','1',2),e('A2','2',1)]
        self.assertEqual(list(detect(rows)),[])
        rows.append(e('A2','3',2))
        self.assertEqual([r['case_id'] for k,r in detect(rows)],['A2'])
    @unittest.skipUnless((ROOT/'api.db').exists(),'snapshot needed')
    def test_counts(self):
        with TestClient(make_app(ROOT/'api.db')) as c, closing(connect(ROOT/'api.db')) as db:
            cases=set();docs=set()
            for a,k in list(RULES.items())+[('Clear Invoice','early')]:
                if k=='early': pairs=db.execute('select case_id,doc from items where early=1').fetchall()
                else:pairs=db.execute('select case_id,doc from items join events using(case_id) where activity=? group by case_id,doc having count(distinct ts)>=2',(a,)).fetchall()
                cases.update(x[0] for x in pairs);docs.update(x[1] for x in pairs)
                res=c.get('/api/v1/risks',params=dict(kind=k)).json()
                self.assertEqual(res['meta']['total'],len(pairs))
                for r in res['data']['rows']:
                    x,y=[db.execute('select ts,activity from events where case_id=? and seq=?',(r['case_id'],j)).fetchone() for j in [r['seq'],r['related_seq']]]
                    self.assertEqual(x[1],a)
                    self.assertEqual(x[0]<y[0],k=='early')
            self.assertEqual((len(cases),len(docs)),(res['data']['distinct_cases'],res['data']['distinct_docs']))
            self.assertEqual(c.get('/api/v1/risks?kind=bad').status_code,422)
