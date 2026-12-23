import unittest,sqlite3
from audit import ROOT,derive,support,K,B

class Audit(unittest.TestCase):
    def setUp(self):
        db=sqlite3.connect((ROOT/'audit.db').as_uri()+'?mode=ro',uri=True)
        self.addCleanup(db.close)
        self.q=db.execute
    def test_flags(self):
        self.assertEqual(derive('Consignment','true','false'),K)
        self.assertEqual(derive('Standard','true','false'),B)
        self.assertEqual(derive('Standard','false','true'),'?')
        self.assertEqual(self.q('select count(*) from case_quality where official!=derived').fetchone()[0],0)
    def test_time(self):
        self.assertEqual(support([1,2,2,4],2),(1,2,1))
        self.assertEqual(support([1,4],3),(1,0,1))
    def test_key(self):
        self.assertEqual(self.q("select source_row from event_keys where id='2000000000_00001' and seq=9").fetchone(),(10,))
        self.assertEqual(self.q("select count(*) from event_keys").fetchone(),(1595923,))
    def test_scope(self):
        self.assertEqual(self.q("select count(*),sum(scope='simple') from case_quality").fetchone(),(251734,151360))
        self.assertEqual(self.q("select count(*) from candidate").fetchone(),(228760+194393,))
    def test_clear(self):
        self.assertEqual(self.q("select gr_before,gr_after,ir_before from candidate where id='2000013508_00001' and seq=12").fetchone(),(0,1,1))
