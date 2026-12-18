"""Additional independent raw-to-keys workflows; no product imports."""
import io
import sqlite3
from benchmarks.v040.native import NAMES,KEYS,MONEY,cents,native_rows

def pandas_index(pair):
    import pandas as pd
    result=set()
    for t,names in NAMES.items():
        def data(raw):
            frame=pd.read_csv(io.BytesIO(raw[t]),dtype=str,na_filter=False,encoding="utf-8-sig")
            frame[MONEY[t]]=frame[MONEY[t]].map(cents)
            return frame.set_index(KEYS[t])
        a,b=map(data,pair)
        common=a.index.intersection(b.index,sort=False)
        # Align explicitly by identity before comparing non-key values.
        left=a.loc[common]
        right=b.loc[common]
        mod=left.ne(right).any(axis=1)
        result.update((t,"modified",*k) for k in common[mod.to_numpy()])
        result.update((t,"removed",*k) for k in a.index.difference(b.index,sort=False))
        result.update((t,"added",*k) for k in b.index.difference(a.index,sort=False))
    return result

def sqlite_keys(pair):
    result=set()
    db=sqlite3.connect(":memory:")
    try:
        for t,cols in NAMES.items():
            key=KEYS[t]
            select=", ".join(key)
            # Column names come only from static benchmark schemas.
            definitions=", ".join(f'{f} {"INTEGER" if f==MONEY[t] else "TEXT"} NOT NULL' for f in cols)
            parameters=", ".join("?" for _ in cols)
            for alias,raw in zip(("a","b"),pair):
                db.execute(f"CREATE TABLE {alias} ({definitions}, PRIMARY KEY ({select})) WITHOUT ROWID")
                db.executemany(f"INSERT INTO {alias} VALUES ({parameters})",native_rows(raw,t))
            join=" AND ".join(f"a.{f}=b.{f}" for f in key)
            changed=" OR ".join(f"a.{f}<>b.{f}" for f in cols if f not in key)
            akeys=", ".join(f"a.{f}" for f in key)
            bkeys=", ".join(f"b.{f}" for f in key)
            result.update((t,"modified",*r) for r in db.execute(f"SELECT {akeys} FROM a JOIN b ON {join} WHERE {changed}"))
            result.update((t,"removed",*r) for r in db.execute(f"SELECT {akeys} FROM a LEFT JOIN b ON {join} WHERE b.{key[0]} IS NULL"))
            result.update((t,"added",*r) for r in db.execute(f"SELECT {bkeys} FROM b LEFT JOIN a ON {join} WHERE a.{key[0]} IS NULL"))
            db.execute("DROP TABLE a");db.execute("DROP TABLE b")
    finally:
        db.close()
    return result
