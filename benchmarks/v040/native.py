"""The unchanged native Python/pandas v030 adapters; no extra validation.
Only invoked on the original benchmark schema. Optional pandas is imported
by the timing runner. No third-party dependencies for correctness replay.
"""
import csv
import io
from operator import itemgetter
from benchmarks.v030 import challenge as c
NAMES = {t: head.split() for t,head in c.HEAD.items()}
KEYS = {t: [cols[i] for i in c.KEYS[t]] for t,cols in NAMES.items()}
MONEY = {t: cols[c.AMOUNT[t]] for t,cols in NAMES.items()}
COLUMNS = {t: ["amount" if f == MONEY[t] else f for f in cols] for t,cols in NAMES.items()}

def cents(value):
    """The generator emits only unsigned decimals with at most two fractional digits."""
    whole, _, part = value.partition(".")
    return int(whole + part.ljust(2, "0"))

def keyed_diff(t, a, b):
    result = {(t,"modified",*k) for k, value in a.items() if k in b and value != b[k]}
    result.update((t,"added",*k) for k in b.keys()-a.keys())
    result.update((t,"removed",*k) for k in a.keys()-b.keys())
    return result

def native_rows(raw,t):
    reader = csv.reader(io.StringIO(raw[t].decode("utf-8-sig"), newline=""))
    head = next(reader)
    project = itemgetter(*(head.index(k) for k in NAMES[t]))
    money = c.AMOUNT[t]
    for row in reader:
        values = list(project(row))
        values[money] = cents(values[money])
        yield values

def python_csv(pair):
    out = set()
    for t, cols in NAMES.items():
        key = itemgetter(*c.KEYS[t])
        values = itemgetter(*(i for i in range(len(cols)) if i not in c.KEYS[t]))
        a,b = ({key(r):values(r) for r in native_rows(raw,t)} for raw in pair)
        out.update(keyed_diff(t,a,b))
    return out

def frame_keys(pair, *, raw=False):
    import pandas as pd
    result = set()
    for t in NAMES:
        def frame(data):
            if raw:
                df = pd.read_csv(io.BytesIO(data[t]),dtype=str,na_filter=False,encoding="utf-8-sig")
                df[MONEY[t]] = df[MONEY[t]].map(cents)
                return df
            return pd.DataFrame.from_records(data.rows[t],columns=COLUMNS[t])
        left,right = map(frame,pair)
        # IDs are unique within each source. Remove identical records in both.
        both = pd.concat([left,right],ignore_index=True)
        changed = both.loc[~both.duplicated(keep=False),KEYS[t]]
        if changed.empty:
            continue
        earlier = changed.index < len(left)
        a = set(changed[earlier].itertuples(index=False,name=None))
        b = set(changed[~earlier].itertuples(index=False,name=None))
        result.update((t,"modified",*k) for k in a & b)
        result.update((t,"added",*k) for k in b - a)
        result.update((t,"removed",*k) for k in a - b)
    return result
