"""Optional paired measurement. No external packages are imported by the app."""
import csv
import gc
import io
import json
from operator import itemgetter
import os
import sys

import csv_diff
import pandas as pd

from benchmarks.v020.timing import versions, measure
from rebatecheck import inputs
from rebatecheck.changes import changed_keys
from . import challenge as c, seal, study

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


def python_keys(pair):
    out = set()
    for t, columns in COLUMNS.items():
        key = itemgetter(*KEYS[t])
        values = itemgetter(*(f for f in columns if f not in KEYS[t]))
        left, right = ({key(r): values(r) for r in batch.rows[t]} for batch in pair)
        out.update(keyed_diff(t, left, right))
    return out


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


def csv_table(t, rows, key):
    # Keep monetary values as exact strings during nested comparison.
    out = {}
    for row in rows:
        entry = row.copy()
        entry.pop("source",None)
        entry["amount"] = str(entry["amount"])
        out[key(entry)] = entry
    return out


def diff_keys(pair, *, raw=False):
    result = set()
    for t in NAMES:
        key = itemgetter(*KEYS[t])
        def table(data):
            if raw:
                rows = (dict(zip(COLUMNS[t],row)) for row in native_rows(data,t))
            else:
                rows = data.rows[t]
            return csv_table(t, rows, key)
        a,b = map(table,pair)
        if not a or not b:
            result.update(keyed_diff(t,a,b))
            continue
        diff = csv_diff.compare(a,b)
        for action in ("added","removed"):
            result.update((t,action,*key(row)) for row in diff[action])
        result.update((t,"modified",*row["key"]) for row in diff["changed"])
    return result


def frame_keys(pair, *, raw=False):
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


def validated(pair):
    return inputs.parse(pair[0]), inputs.parse(pair[1])


def strict(method):
    return lambda pair: method(validated(pair))


PARSED = dict(rebatecheck=lambda pair: changed_keys(*pair), python=python_keys,
              csv_diff=diff_keys, pandas=frame_keys)
STRICT = {name:strict(fn) for name,fn in PARSED.items()}
CSV = dict(rebatecheck=STRICT["rebatecheck"],python=python_csv,
           csv_diff=lambda pair: diff_keys(pair, raw=True),
           pandas=lambda pair: frame_keys(pair, raw=True))
PANELS = dict(validated=PARSED, csv=CSV, strict=STRICT)


def accuracy(seed, count):
    expected = {}
    observations = {panel:{name:{} for name in methods} for panel,methods in PANELS.items()}
    for i,(a,b,labels) in enumerate(c.cases(seed,count)):
        expected[i] = labels
        records = validated((a,b))
        for panel,methods in PANELS.items():
            for method,fn in methods.items():
                observations[panel][method][i] = fn(records if panel=="validated" else (a,b))
    return {panel:{method:dict(scores=c.score(expected,obs),predictions_sha256=study.certificate(obs))
                   for method,obs in methods.items()} for panel,methods in observations.items()}


def evaluate(seed,count, *, development=False):
    if os.environ.get("PYTHONHASHSEED") != "0" or not gc.isenabled():
        raise RuntimeError("Use PYTHONHASHSEED=0 with GC enabled")
    environment = versions()
    acc = accuracy(seed,count)
    print(f"Scored {count} pairs across all panels",file=sys.stderr,flush=True)
    panels = {name:{} for name in PANELS}
    for name in c.PROFILES:
        a,b,labels = c.profile(seed,name)
        records = validated((a,b))
        n = sum(len(rows) for batch in records for rows in batch.rows.values())
        for panel,methods in PANELS.items():
            data = records if panel=="validated" else (a,b)
            if development and name in ("dense","needle","medium"):
                for method,fn in methods.items():
                    if fn(data) != labels:
                        raise AssertionError(f"{name} {panel} {method} disagrees")
                print(f"Development outputs match for {name} / {panel}",file=sys.stderr,flush=True)
                continue
            row = measure(methods, data, labels)
            panels[panel][name] = dict(records=n,items=len(labels),**row)
            print(f"Completed {name} / {panel}",file=sys.stderr,flush=True)
    return dict(seed=seed, batches=count,versions=environment,accuracy=acc,panels=panels)


if __name__ == "__main__":
    if sys.argv[1:] == ["--dev"]:
        outcome = evaluate(c.DEV,25,development=True)
    elif not sys.argv[1:]:
        outcome = evaluate(seal.locked_seed(),c.COUNT)
    else:
        raise SystemExit("Use --dev to check development data or no arguments for a full replay")
    print(json.dumps(outcome,indent=2))
