"""Exercise the claims/postings span prototype and its fallback, not timings."""
import argparse
import json
from unittest.mock import patch

from benchmarks.v090 import study
from rebatecheck import inputs
from training.probe_post_fused import path_audit, track, outcome
from training.test_gate import claim, controls, files


def checks():
    native=inputs._native
    rows = [claim(s='A"Ω',b="01",c=f"C{i:05d}",sku='X,"Y"',amount="9999999999999.99")
            for i in range(5100)]
    rows[20][3]="02"
    # Same claim ID under distinct lines or scope; no string concatenation.
    rows += [['A"Ω',"01","C00020","01",'X,"Y"',"1.01"],
             ['A"Ω',"02","C00020","02",'X,"Y"',"1.01"]]
    a=files(rows)
    edited=[r[:] for r in rows]
    edited[7][-1]="9999999999999.98"
    edited[20][4]='X,"Z"'
    edited.pop(40)
    edited.append(['N"Q',"01","0001","001",'a,"b"',"1.00"])
    b=files(list(reversed(edited)),recode=True)
    # The strict Python reader treats interior quotes in unquoted fields as
    # literal bytes. Verify equality/hash across those two valid encodings.
    b["claims"]=b["claims"].replace(b'"A""\xce\xa9"',b'A"\xce\xa9')
    exact={
        ("claims","modified",'A"Ω',"01","C00007","01"),
        ("claims","modified",'A"Ω',"01","C00020","02"),
        ("claims","removed",'A"Ω',"01","C00040","01"),
        ("claims","added",'N"Q',"01","0001","001"),
    }
    wrong = [r[:] for r in edited]
    wrong[-1][4]="bad\x00value"
    duplicate = files(edited+[edited[-1]],recode=True)
    wrongcontrol=controls(b)
    wrongcontrol["claims"]["usd"]="1.00"
    cases = [
        (a,b,{},exact,[True],[True]),
        (a,files(edited+[edited[100]], recode=True),{},"repeated identifier",[True],[False]),
        (a,duplicate,{},"repeated identifier",[True],[False]),
        (a,files(wrong, recode=True),{},"Missing or invalid sku",[True],[False]),
        (a,{**b,"claims":b["claims"]+b'"unclosed'},{},"unexpected end of data",[True],[False]),
        (a,files([]),{},"must include at least one claim",[],[]),
        (a,b,{"reference_controls":controls(a),"controls":controls(b)},exact,[],[]),
        (a,b,{"controls":wrongcontrol},"amount control",[],[]),
    ]
    for j,(left,right,kwargs,exp,index,compare) in enumerate(cases):
        built, compared = [], []
        with patch.object(native,"_posting_index",track(native._posting_index,built)), \
             patch.object(native,"_posting_compare",track(native._posting_compare,compared)):
            got=outcome(left,right,**kwargs)
        with patch.object(inputs,"_native",None):
            pure=outcome(left,right,**kwargs)
        study.check(got==pure,f"Backend mismatch {j}: {got!r} vs {pure!r}")
        study.check(got==exp if isinstance(exp,set) else exp in got, f"Unexpected result {j}: {got!r}")
        study.check((built,compared)==(index,compare), f"Wrong paths {j}: {built} {compared}")
    # Projected escape length, leading/trailing whitespace and malformed
    # closing quotes are resolved exactly by the tokenizer or its fallback.
    probe=native._post_span_probe
    for s, accepted in (('a""b', True),('x'+('""'*1024),False),
                        ('""'*1024, True),(' ""',False),('"" ',False)):
        line=f'A,B,"{s}",P,1\n'.encode()
        end,out=probe(line,0,131072,5,(0,1,2,3,4))
        study.check(bool(out)==accepted and end==(len(line) if accepted else 0),
                    "Escaped length or lexical refusal")
    print(json.dumps(dict(exact_result_and_fallback_checks=len(cases)+5)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed")
    args=p.parse_args()
    checks()
    if args.seed:
        path_audit(args.seed)


if __name__=="__main__":
    main()
