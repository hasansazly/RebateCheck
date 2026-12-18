"""Frozen synthetic dialect and near-limit challenge, no engine imports."""
import csv
import io
import random
from decimal import Decimal
from benchmarks.v050 import challenge as prev

DEV = "csv-margin-dev-060"
PROFILES = prev.PROFILES + ("near_limit",)
NEW_COUNT = 250
oracle = prev.oracle
HEAD, KEYS, AMOUNT = prev.HEAD, prev.KEYS, prev.AMOUNT

def reencode(raw, mapping, seed, *, near_limit=False):
    rng = random.Random(seed)
    output, maps = {}, {}
    for t, blob in raw.items():
        rows = list(csv.reader(io.StringIO(blob.decode("utf-8-sig"), newline="")))
        head = rows.pop(0)
        rows = [row for row in rows if row]
        fieldmap = mapping[t] if mapping else {f:f for f in HEAD[t]}
        if near_limit and t == "postings":
            # Compact original rows plus a large ignored cell per row: close to
            # the allowed 5 MiB limit without relying on a particular seed.
            head.append("Unused attachment metadata")
            length = 90
            for row in rows:
                row.append('meta,"Ω"\n'+("x"*length))
        order = list(range(len(head)))
        rng.shuffle(order)
        def record(row, i):
            stream = io.StringIO(newline="")
            end = ("\r\n","\n","\r")[i%3]
            # Always protect CR/LF in cells, including a CR-only terminator.
            writer = csv.writer(stream, lineterminator="\r\n",
                                quoting=csv.QUOTE_ALL if (i+rng.randrange(2))%3==0 else csv.QUOTE_MINIMAL)
            writer.writerow([row[j] for j in order] if row else [])
            return stream.getvalue()[:-2]+end
        out = [record(head,0)]
        for i,row in enumerate(rows,1):
            if i%67==0: out.append(record([],i))
            out.append(record(row,i))
        # Final row with/without a terminator; preserve BOM and exact Unicode.
        result = "".join(out)
        if rng.randrange(2): result = result.rstrip("\r\n")
        data = result.encode("utf-8-sig" if rng.randrange(2) else "utf-8")
        assert len(data) <= 5*1024*1024, (t,len(data))
        output[t],maps[t]=data,fieldmap
    return output,maps

def dialect(seed,n=72,*,cosmetic=False,near_limit=False):
    a,ma,b,mb,k = prev.prev.mixed(seed,n,cosmetic=cosmetic,wide=False)
    a,ma = reencode(a,ma,seed+"/a",near_limit=near_limit)
    b,mb = reencode(b,mb,seed+"/b",near_limit=near_limit)
    return a,ma,b,mb,k

def cases(seed):
    yield from prev.cases(seed)
    for i in range(NEW_COUNT):
        yield dialect(f"{seed}/dialect/{i}",72,cosmetic=i%5==0)

def profiles(seed,name):
    if name=="near_limit": return dialect(seed+"/near_limit",25000,near_limit=True)
    return prev.profiles(seed,name)

def controls(raw,mapping):
    result={}
    for t,blob in raw.items():
        head=mapping[t][HEAD[t][AMOUNT[t]]] if mapping else HEAD[t][AMOUNT[t]]
        records=list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"),newline="")))
        result[t]={"rows":len(records),"usd":format(sum((Decimal(row[head]) for row in records), Decimal(0)),".2f")}
    return result

def invalid(seed):
    yield from prev.invalid(seed)
    a,ma,_,_,_=dialect(seed+"/invalid",64)
    t="claims"
    base=a[t]+(b"" if a[t].endswith((b"\n",b"\r")) else b"\n")
    for i,suffix in enumerate((b'"x',b'"x"tail,1\n',b'"x"\x00\n',b'x,\xff\n',b'a,b,c\n',b'"\r\n',b'\x00\n')):
        yield f"dialect-invalid-{i}",dict(a,claims=base+suffix),ma,None
