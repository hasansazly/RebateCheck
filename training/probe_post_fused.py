"""Check the disposable fused posting experiment, including actual admission."""
import argparse
import json
from unittest.mock import patch

from rebatecheck import changes, inputs
from training.test_gate import claim, controls, files, findings
from benchmarks.v090 import study


def outcome(a,b,**kwargs):
    try:
        return findings(a,b,**kwargs)
    except ValueError as e:
        return str(e)


def track(call, seen):
    def logged(*args):
        result=call(*args)
        seen.append(result is not None)
        return result
    return logged


def path_audit(seed):
    for profile in study.PROFILES:
        a, ma, b, mb, truth = study.c.profiles(seed, profile)
        before, after = [], []
        native = inputs._native
        with patch.object(native,"_posting_index",track(native._posting_index,before)), \
             patch.object(native,"_posting_compare",track(native._posting_compare,after)):
            actual = changes.changed_csv_keys(a,ma,b,mb)
        study.check(actual == study.c.oracle(a,ma,b,mb) == truth, "Audited path is inexact")
        print(json.dumps(dict(profile=profile, seed=seed, index=before, comparison=after)), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", help="Additionally record actual posting-path use by profile")
    args = p.parse_args()
    native = inputs._native
    rows = [["Σ","01","Memo",f"P{i:05d}","9999999999999.99"] for i in range(5900)]
    rows += [["S|N","B","M,E","0001","1"],["S","N|B","M,E","0001","1"],
             ["Å","N","M","01","1"],["A\u030a","N","M","01","1"]]
    next_rows = [r[:] for r in rows]
    next_rows[123][4] = "9999999999999.98"
    next_rows[-1][2] = "N"
    next_rows.pop(250)
    next_rows += [["new","scope","M","0001","1"]]
    expected = {("postings","modified","Σ","01","P00123"),
                ("postings","modified","A\u030a","N","01"),
                ("postings","removed","Σ","01","P00250"),
                ("postings","added","new","scope","0001")}
    a = files([claim()],p=rows)
    def current(rows):
        return files([claim()],p=rows,recode=True)
    b = current(next_rows)
    unsupported = [r[:] for r in next_rows]
    unsupported[-1][2] = 'Needs "quoted" memo'
    bad_money = [r[:] for r in next_rows]
    bad_money[-1][4] = "0"
    dup_known = next_rows+[next_rows[1]]
    dup_added = next_rows+[next_rows[-1]]
    shortest = {**b,"postings":b["postings"]+b'A,short\n'}
    bad_quote = {**b,"postings":b["postings"]+b'"Unterminated'}
    over_cap = current(next_rows+[["X","Y","M",f"X{i}","1"] for i in range(25000-len(next_rows)+1)])
    invalid_ref = files([claim()],p=rows+[rows[-1]])
    cases = [
        (a,b,{},expected,True,True),
        (a,current(unsupported),{},expected,True,False),
        (a,current(bad_money),{},"Use positive amounts",True,False),
        (a,current(dup_known),{},"repeated identifier",True,False),
        (a,current(dup_added),{},"repeated identifier",True,False),
        (a,shortest,{},"Column count",True,False),
        (a,bad_quote,{},"unexpected end of data",True,False),
        (a,over_cap,{},"More than 25,000",True,False),
        (invalid_ref,b,{},"repeated identifier",False,None),
        (a,b,{"reference_controls":controls(a),"controls":controls(b)},expected,None,None),
    ]
    for j,(a,b,kwargs,expected,index,accepted) in enumerate(cases):
        built, compared = [], []
        with patch.object(native,"_posting_index",track(native._posting_index,built)), \
             patch.object(native,"_posting_compare",track(native._posting_compare,compared)):
            got = outcome(a,b,**kwargs)
        with patch.object(inputs,"_native",None):
            pure = outcome(a,b,**kwargs)
        study.check(got == pure, f"Backend output mismatch {j}: {got!r} != {pure!r}")
        study.check(got == expected if isinstance(expected,set) else expected in got, f"Wrong expectation {j}")
        study.check(built == ([] if index is None else [index]) and
                    compared == ([] if accepted is None else [accepted]), f"Wrong path {j}")
    print(json.dumps(dict(exact_result_and_fallback_checks=len(cases))))
    if args.seed:
        path_audit(args.seed)


if __name__ == "__main__":
    main()
