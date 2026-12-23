from dfg import *
import unittest
class Graph(unittest.TestCase):
    def test_cross(self):
        for row in [('y',2),('x',3)]:
            with self.assertRaises(ValueError):validate([('x',1),row])
    def test_block(self):
        a=[('x',1,'A',1),('x',2,'B',1),('x',3,'A',2)]
        b=[a[1],a[0],a[2]]
        self.assertEqual(Counter(links(a,True)),Counter(links(b,True)))
        self.assertNotEqual(list(links(a,False)),list(links(b,False)))
        self.assertEqual(rank(Counter(dict.fromkeys('abcdef',2)))['effective'],6)
    def test_sql(self):
        data=json.loads((ROOT/'discovery.json').read_text())
        db=sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)
        self.addCleanup(db.close)
        sql="""with x as (select case_id,activity,ts,lead(activity) over w b,lead(ts) over w u
        from events window w as (partition by case_id order by seq))
        select category,activity,b,count(*),count(distinct case_id),sum(ts=u) from x join items using(case_id)
        where b is not null group by 1,2,3"""
        self.assertEqual(set(db.execute(sql)),{(cat,e['a'],e['b'],e['transition_count'],e['case_count'],e['tie_count']) for cat,d in data.items() for e in d['graphs']['raw0']['edges']})
        self.assertEqual(set(db.execute('select category,activity,count(*),count(distinct case_id) from events join items using(case_id) group by 1,2')),{(cat,a,*v[:2]) for cat,d in data.items() for a,v in d['graphs']['raw0']['nodes'].items()})
        d=data['3-way match, invoice after GR']
        self.assertEqual(d['quality']['service_with_ses'],5604)
        self.assertEqual(d['quality']['no_clear'],5506)
        self.assertEqual(sum(e['transition_count'] for e in d['graphs']['exact0']['edges']),174190)

    def test_boundary(self):
        with self.assertRaises(ValueError):list(links([('x',1,'A',1),('y',2,'B',2)],True))
        r=rank(Counter(dict.fromkeys('abcdef',2)))
        self.assertEqual((r['fixed5'],r['including_ties']),(10,12))
        rows=[('x',j,j,j//8) for j in range(15)]
        self.assertEqual(len(list(links(rows,True))),56)

    def test_strict(self):
        data=json.loads((ROOT/'discovery.json').read_text())
        for d in data.values():
            raw,exact=d['graphs']['raw1'],d['graphs']['exact1']
            self.assertEqual(raw['edges'],exact['edges'])
            for a,v in raw['nodes'].items():
                self.assertEqual(v[1:],exact['nodes'][a][1:])
                self.assertGreaterEqual(v[0],exact['nodes'][a][0])
            for g in (raw,exact):
                self.assertTrue(all('transition_count' not in e and e['possible_pair_count']>=e['case_count'] for e in g['edges']))
                for j in (2,3):self.assertGreaterEqual(sum(n[j] for n in g['nodes'].values()),d['cases'])
            def pairs(g):return Counter({(e['a'],e['b']):e['possible_pair_count'] for e in g['edges']})
            self.assertEqual(pairs(raw),pairs(d['split']['ses']['raw1'])+pairs(d['split']['non_ses']['raw1']))
        d=data['3-way match, invoice after GR']
        self.assertEqual(d['quality']['simple_service_with_ses'],820)
        early=[r for d in data.values() for r in d.get('early',[])]
        self.assertEqual((len(early),sum(r[4] for r in early),sum(r[5] for r in early)),(16,3,13))

