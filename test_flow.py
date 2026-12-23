import sqlite3, unittest
from build import ROOT
from trace import SQL

class Flow(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
        self.addCleanup(self.db.close)
        self.q=self.db.execute

    def test_counts(self):
        self.assertEqual(self.q('select count(distinct doc),count(*),(select count(*) from events) from items').fetchone(),(76349,251734,1595923))

    def test_integrity(self):
        self.assertIsNone(self.q('pragma foreign_key_check').fetchone())

    def test_cycles(self):
        self.assertEqual(self.q("""select count(*),sum(ir<gr),sum(cl<max(ir,gr)),
            sum(ir<gr and cl<max(ir,gr)),sum(ir<gr and category like '%after GR')
            from cycles""").fetchone(),(151360,12254,16,13,0))

    def test_trace(self):
        rows=list(self.q(SQL,('2000000000',)))
        self.assertEqual([r[5] for r in rows[8:12]],['Vendor creates invoice','Record Goods Receipt','Record Invoice Receipt','Clear Invoice'])

    def test_boundaries(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.executescript((ROOT/'schema.sql').read_text(encoding='utf-8-sig'))
        for i,cat in enumerate(['3-way match','3-way match','Consignment','2-way match','3-way match','3-way match']):
            db.execute('insert into items(case_id,doc,item,category) values (?,1,?,?)',(str(i),str(i),cat))
            acts=['Record Goods Receipt','Record Invoice Receipt','Clear Invoice']
            acts=[acts[:1],acts[1:],acts,acts,acts+['Cancel Goods Receipt'],acts+acts[:1]][i]
            for j,a in enumerate(acts,1):
                db.execute("insert into events(case_id,seq,activity,ts) values(?,?,?,'2018-01-01T00:00:00.000Z')",(str(i),j,a))
        db.executescript((ROOT/'cycles.sql').read_text(encoding='utf-8-sig'))
        self.assertEqual(db.execute('select count(*) from cycles').fetchone()[0],0)
