import unittest,sqlite3,tempfile
from pathlib import Path
from launch import ROOT,check_files,ready
from contextlib import closing

class Launcher(unittest.TestCase):
    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(RuntimeError,'api.db'):check_files(Path(d))

    def test_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'frontend/dist/assets').mkdir(parents=True)
            (root/'frontend/dist/index.html').write_text('"/app/assets/x.js"')
            for name in ['frontend/dist/assets/x.js','server.py','api.py']:(root/name).touch()
            for file,sql in [('api.db',"create table snapshot as select 'a' version"),('quality.db',"create table version as select 'b' id")]:
                with closing(sqlite3.connect(root/file)) as db:db.execute(sql)
            with self.assertRaisesRegex(RuntimeError,'版本不一致'):check_files(root)

    @unittest.skipUnless((ROOT/'api.db').is_file(),'local deployment')
    def test_cold_and_reuse(self):
        with ready(0) as (base,worker):
            self.assertTrue(worker.is_alive())
            with ready(int(base.split(':')[-1])) as (url,other):
                self.assertIsNone(other)
                self.assertEqual(url,base)
            self.assertTrue(worker.is_alive())
        self.assertFalse(worker.is_alive())
