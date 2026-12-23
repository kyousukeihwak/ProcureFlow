import sqlite3, sys
from build import ROOT
from contextlib import closing

SQL = """select i.case_id,category,vendor,seq,ts,activity,amount_raw
from items i join events e using(case_id)
where doc=? order by item,seq"""

if __name__=='__main__':
    with closing(sqlite3.connect((ROOT/'flow.db').as_uri()+'?mode=ro',uri=True)) as db:
        for row in db.execute(SQL,(sys.argv[1],)):
            print(*row,sep=' | ')
