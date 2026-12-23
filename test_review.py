import unittest,sqlite3,random
from review import ROOT,G,I,C,S,X,A,B,K,T,profile,parts,evaluate,scenario

def fixture(pattern):
    acts=dict(g=G,i=I,c=C,s=S,x=X)
    return [(j,acts[a],f'2018-01-01T00:00:{j:02}.000Z') for j,a in enumerate(pattern,1)]
def ev(p,cat=A,kind='Standard'):
    return list(evaluate(fixture(p),cat,kind))
class Review(unittest.TestCase):
    def setUp(self):
        db=sqlite3.connect((ROOT/'review.db').as_uri()+'?mode=ro',uri=True)
        self.addCleanup(db.close)
        self.q=db.execute
    def test01(self):self.assertEqual(ev('gic')[-1][7],'SINGLE')
    def test02(self):self.assertEqual(ev('ggi')[0][7],'MULTI')
    def test03(self):self.assertEqual(ev('giic')[-1][7],'MULTI')
    def test04(self):self.assertEqual(ev('gicgic')[1],ev('gic')[1])
    def test05(self):self.assertEqual(ev('gcg')[0][3],1)
    def test06(self):self.assertEqual(ev('igc',B)[0][7],'ADVANCE')
    def test07(self):self.assertEqual(ev('icg')[-1][7],'NONE')
    def test08(self):self.assertEqual(ev('ic',T)[1][7],'SINGLE')
    def test09(self):self.assertEqual(ev('gg',K),[])
    def test10(self):self.assertEqual(ev('sic',A,'Service')[0][2],S)
    def test11(self):
        r=[(j,a,'same') for j,a,t in fixture('gic')]
        self.assertEqual([x[7] for x in evaluate(r,A,'Standard')],['TIED','TIED'])
    def test12(self):self.assertEqual(ev('gxc')[0][8:11],(0,0,1))
    def test13(self):
        self.assertEqual(ev('gxgc')[0][8],1)
        self.assertEqual(ev('gicx')[1],ev('gic')[1])
    def test14(self):
        r=[(1,G,'t','5','a','b'),(2,G,'t','5','a','b')]
        self.assertEqual(len(parts(r,'exact')[0]),2)
        self.assertEqual(len(parts(r,'raw')),2)
    def test15(self):
        self.assertEqual(len(parts(fixture('gg'),'exact')),2)
        self.assertEqual(self.q('select count(*) from near_pair').fetchone()[0],26934)
    def test16(self):
        self.assertEqual(profile(['5']*12),'constant')
        with self.assertRaises(ValueError):list(evaluate([(1,G,'t','money')],A,'Standard'))
    def test17(self):self.assertEqual(ev('sssi',A,'Service')[0][3],3)
    def test18(self):
        self.assertEqual(ev('g'),[])
        self.assertEqual(ev('ic')[1][3],0)
        self.q("attach database 'file:flow.db?mode=ro' as f")
        self.assertEqual(self.q("""select count(*) from scenario_assignment s
        left join events a on a.case_id=s.id and a.seq=s.clear_seq
        left join events b on b.case_id=s.id and b.seq=s.ir_seq
        where a.activity is not ? or b.activity is not ? or a.ts<=b.ts""",(C,I)).fetchone()[0],0)
    def test19(self):
        r=fixture('giic')
        self.assertEqual(scenario(r,'FIFO')[0][1],2)
        self.assertEqual(scenario(r,'LIFO')[0][1],3)
        self.assertEqual(list(evaluate(r,A,'Standard'))[-1][7],'MULTI')
    def test20(self):
        self.assertEqual(self.q('select count(*),sum(lines),sum(events) from document_profile').fetchone(),(76349,251734,1595923))
        self.assertEqual(sum(any(x[7]=='NONE' for x in ev(p)) for p in ['gic','ic']),1)
    def test_properties(self):
        randomizer=random.Random(42)
        for _ in range(100):
            r=fixture(''.join(randomizer.choices('gicx',k=20)))
            for j,a,rec,g,h,i,k,state,lo,li,flag in evaluate(r,A,'Standard'):
                self.assertTrue(0<=lo<=g and 0<=li<=i)
                self.assertEqual(g,sum(b==G and m<j for m,b,t in r))

