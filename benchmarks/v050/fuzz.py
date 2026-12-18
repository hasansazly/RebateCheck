"""Independent deterministic lexical and malformed-row differential audit."""
import random
import csv
import io
import json
from . import history,challenge
from rebatecheck import inputs,changes

def encode(rows):
    s=io.StringIO(newline="")
    csv.writer(s,lineterminator="\r\n").writerows(rows)
    return s.getvalue().encode()

def verdict(parser,raw):
    try:
        return ("valid",json.dumps(vars(parser.parse(raw)),ensure_ascii=True,separators=(",",":")))
    except ValueError as exc:
        return ("invalid",str(exc))

def check(seed):
    rng=random.Random(seed)
    raw,_,_,_,_=challenge.prev.mixed(seed,16,cosmetic=True)
    rows=list(csv.reader(io.StringIO(raw["claims"].decode(),newline="")))
    r=rows[1][:]
    def edit(position,value):
        changed=r[:]
        changed[position]=value
        return dict(raw,claims=encode([rows[0],changed,*rows[2:]]))
    amount=["","0","0.01","9999999999999.99","0000000000001","1.","1.0","1e3","١٢.٣٤","１.１","1\x00","0.001"]
    amount += ["".join(rng.choices("0123456789.+-e \u0661",k=rng.randrange(1,21))) for _ in range(1500)]
    amount += [challenge.prev.money(rng.randrange(10**15),bool(i%2)) for i in range(1500)]
    text=[""," ","x\u200b","\ufeffx","x\u00a0","\u001cx","x\x00","x\u009f","x\n","x"*1024,"x"*1025]
    # Exhaust all C0/C1 and common whitespace/format boundaries; sample full Unicode.
    chars=[chr(i) for i in range(160)]+[chr(i) for i in (0x1680,0x2000,0x2003,0x200b,0x2028,0x2029,0x202f,0x205f,0x3000,0xfeff,0x1f600)]
    chars += [chr(i) for i in (rng.randrange(0x110000) for _ in range(1000)) if not 0xd800<=i<=0xdfff]
    for ch in chars:
        text.extend((ch+"x","x"+ch,"x"+ch+"y"))
    total=0;valid=0
    with history.modules() as (prior,_,__):
        for p,seq in ((5,amount),(4,text)):
            for value in seq:
                damaged=edit(p,value)
                expected=verdict(prior,damaged)
                actual=verdict(inputs,damaged)
                if expected!=actual: raise AssertionError((p,repr(value),expected[0],actual[0]))
                # Key-only mode shares validation; valid rows need exact changed keys.
                try:
                    found=changes.changed_csv_keys(raw,None,damaged,None)
                    observed="valid"
                except ValueError as exc:
                    found=str(exc);observed="invalid"
                if observed!=expected[0] or (observed=="invalid" and found!=expected[1]):
                    raise AssertionError((p,repr(value),observed,expected[0]))
                if observed=="valid" and found!=challenge.oracle(raw,None,damaged,None):
                    raise AssertionError("Lexical key comparison differs")
                total+=1;valid+=observed=="valid"
    return {"cases":total,"valid":valid,"invalid":total-valid}

if __name__=="__main__":
    print(json.dumps(check(challenge.DEV),indent=2))
