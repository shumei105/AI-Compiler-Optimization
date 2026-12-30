"""Build or verify the four-query SQLite workload, using only Python stdlib."""
import csv, hashlib, itertools, json, random, sqlite3, struct
from decimal import Decimal
from pathlib import Path
HERE=Path(__file__).resolve().parent
CONFIRM=json.loads((HERE/'data.json').read_text())
QUERIES=json.loads((HERE/'queries.json').read_text())
ORDER=['first','index','group_sort','join']

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def records(source,skip,n):
    if source is None:
        r=random.Random(42+skip)
        for _ in range(n):
            yield r.randrange(1,8001),r.randrange(1,5001),r.choice([0,0,0,1,1,2,3]),r.randrange(5,40000)
    else:
        events={'view':0,'cart':1,'remove_from_cart':2,'purchase':3}
        with source.open(encoding='utf-8-sig',newline='') as f:
            for row in itertools.islice(csv.DictReader(f),skip,skip+n):
                yield (int(row['product_id']),int(row['user_id']),events[row['event_type']],
                       int((Decimal(row['price'])*100).to_integral_value()))

def create(path,source,skip,n):
    if path.exists(): raise FileExistsError(path)
    con=sqlite3.connect(path)
    try:
        con.executescript("""PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE events(product INTEGER NOT NULL, uid INTEGER NOT NULL, kind INTEGER NOT NULL, cents INTEGER NOT NULL);""")
        con.executemany("INSERT INTO events VALUES (?,?,?,?)",records(source,skip,n))
        if con.execute('SELECT count(*) FROM events').fetchone()[0]!=n: raise ValueError('Not enough CSV rows')
        con.executescript("""CREATE INDEX by_product ON events(product);
        CREATE TABLE products(product INTEGER PRIMARY KEY, avg_cents INTEGER NOT NULL);
        INSERT INTO products SELECT product, CAST(avg(cents) AS INTEGER) FROM events GROUP BY product;
        ANALYZE;""")
    finally: con.close()

def inspect_db(db,folder,source,skip,n):
    con=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('DB integrity error')
        h=hashlib.sha256()
        cnt=0
        for row in con.execute('SELECT product,uid,kind,cents FROM events ORDER BY rowid'):
            h.update(struct.pack('<qqqq',*row))
            cnt+=1
        if cnt!=n: raise ValueError('Wrong number of events')
        ids=','.join(str(x[0]) for x in con.execute('SELECT product FROM products ORDER BY product LIMIT 256'))
        sql=dict(QUERIES)
        sql['index']=sql['index'].split(' IN (')[0]+' IN ('+ids+')'
        ans=[con.execute(sql[k]).fetchall() for k in ORDER]
    finally: con.close()
    if any(not a or len(a)>64 or len(a[0])>4 for a in ans): raise ValueError('Unexpected result shape')
    vals=[x for a in ans for row in a for x in row]
    if any(type(x)!=int for x in vals):raise ValueError('Non-integer reference')
    def arr(z):return '{'+','.join(map(str,z))+'}'
    hdr='static const char *const queries[4]='+arr(json.dumps(sql[k]) for k in ORDER)+';\n'
    hdr+='static const int nr[4]='+arr(len(a) for a in ans)+', nc[4]='+arr(len(a[0]) for a in ans)+';\n'
    hdr+='static const long long expected[]='+arr(str(x)+'LL' for x in vals)+';\n'
    (folder/'oracle.h').write_text(hdr,encoding='ascii')
    (folder/'queries.json').write_text(json.dumps(sql,indent=2))
    meta=dict(source=source,skip=skip,rows=n,bytes=db.stat().st_size,db_sha256=sha(db),
        events_sha256=h.hexdigest(),oracle_sha256=sha(folder/'oracle.h'),reference_sqlite=sqlite3.sqlite_version,
        same_sql_as_kaggle=sql==QUERIES,same_db_as_kaggle=sha(db)==CONFIRM['db_sha256'])
    return meta

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description='Optional independent rebuild from a local CSV')
    ap.add_argument('csv',type=Path)
    ap.add_argument('folder',type=Path,help='new output directory')
    a=ap.parse_args()
    a.folder.mkdir(parents=True,exist_ok=False)
    db=a.folder/'confirm.db'
    create(db,a.csv,720896,262144)
    print(inspect_db(db,a.folder,a.csv.name,720896,262144))
