import unittest,json
from discovery import ROOT,paths,stats
class Discovery(unittest.TestCase):
    def test_ties(self):
        a,b=[('a',1),('b',1)],[('b',1),('a',1)]
        self.assertEqual(paths(a)[1],paths(b)[1])
        self.assertNotEqual(paths(a)[1],paths([('a',1),('b',2)])[1])
    def test_rank(self):
        self.assertEqual(stats([-1,2,3,4]),[4,2,2,4,4])
    def test_snapshot(self):
        data=json.loads((ROOT/'discovery.json').read_text())
        self.assertEqual(len(data),4)
        self.assertEqual(sum(x['cases'] for x in data.values()),251734)
        self.assertEqual(sum(e[2] for d in data.values() for e in d['edges']),1344189)
        self.assertEqual(sum(d['cycles'][0][0] for d in data.values() if d['cycles'][0]),151360)
        for d in data.values():
            for p,n,k,t in d['top']:self.assertEqual(len(p),len(t))
