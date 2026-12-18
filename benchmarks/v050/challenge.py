"""No product imports: generated stress data, independent Decimal oracle."""
import csv
import io
import random
from benchmarks.v040 import challenge as prev

DEV="csv-native-dev-050"
NEW_COUNT=300
PROFILES=prev.PROFILES+("hostile",)
HEAD=prev.HEAD
KEYS=prev.KEYS
AMOUNT=prev.AMOUNT
oracle=prev.oracle

def extra_columns(raw,mapping,seed,*,wide):
    rng=random.Random(seed)
    output={}
    maps={}
    for t,blob in raw.items():
        rows=list(csv.reader(io.StringIO(blob.decode("utf-8-sig"),newline="")))
        head=rows[0]
        # 80 columns on claims; spare empty fields cost little even near ceiling.
        extra=(80-len(head)) if wide and t=="claims" else 2
        headers=head+[f"Unmapped {i}" for i in range(extra)]
        order=list(range(len(headers)))
        rng.shuffle(order)
        stream=io.StringIO(newline="")
        w=csv.writer(stream,lineterminator="\r\n",quoting=csv.QUOTE_MINIMAL)
        w.writerow([headers[i] for i in order])
        for j,row in enumerate(rows[1:]):
            if j%113==0:
                w.writerow([])
            fields=row+['note, "quoted"\r\nsecond line']+[""]*(extra-1)
            w.writerow([fields[i] for i in order])
        output[t]=stream.getvalue().encode("utf-8-sig")
        maps[t]=mapping[t] if mapping else {f:f for f in HEAD[t]}
        assert len(output[t])<=5*1024*1024
    return output,maps

def adversarial(seed,n,*,cosmetic=False,wide=True):
    a,ma,b,mb,truth=prev.mixed(seed,n,cosmetic=cosmetic,wide=False)
    a,ma=extra_columns(a,ma,seed+"/a",wide=wide)
    b,mb=extra_columns(b,mb,seed+"/b",wide=wide)
    return a,ma,b,mb,truth

def cases(seed):
    yield from prev.cases(seed)
    for i in range(NEW_COUNT):
        yield adversarial(f"{seed}/new/{i}",96,cosmetic=i%5==0,wide=i%2==0)

def profiles(seed,name):
    if name=="hostile":
        return adversarial(seed+"/hostile",25000)
    return prev.profiles(seed,name)

def invalid(seed):
    yield from prev.invalid(seed)
    raw,mapping,_,_,_=adversarial(seed+"/bad",64)
    table="claims"
    rows=list(csv.reader(io.StringIO(raw[table].decode("utf-8-sig"),newline="")))
    header=rows[0]; row=[r for r in rows[1:] if r][-1]
    column=header.index(mapping[table]["sku"])
    for i,value in enumerate((" x","x\u00a0","x\x7f","x\u009f","x\x00","x\r\ny","x"*1025,"\u2003x","x\u001f")):
        changed=row[:]; changed[column]=value
        stream=io.StringIO(newline="")
        # Earlier rows intentionally remain valid; replace final row, not duplicate.
        csv.writer(stream).writerows(rows[:-1]+[changed])
        yield f"wide-invalid-{i}",dict(raw,claims=stream.getvalue().encode()),mapping,None
    yield "wide-malformed-tail",dict(raw,claims=raw[table]+b'"not closed'),mapping,None
    yield "wide-invalid-utf8-tail",dict(raw,claims=raw[table]+b"\xfe"),mapping,None
