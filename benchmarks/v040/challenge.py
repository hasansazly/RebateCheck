"""Independent synthetic CSV generator: labels arise from edits, not app outputs."""
import csv
from decimal import Decimal
import io
import random
from benchmarks.v030 import challenge as previous

DEV = "csv-speed-dev-040"
COUNT = 1000
MIXED_COUNT = 200
PROFILES = ("tiny", "medium", "dense", "needle", "mixed", "wide")
HEAD = {t: h.split() for t,h in previous.HEAD.items()}
KEYS = previous.KEYS
AMOUNT = previous.AMOUNT

def rows_for(seed, n):
    rng = random.Random(seed)
    rows = {t: [] for t in HEAD}
    for i in range(n):
        supplier = ('A|B', 'A', 'A,"Ω"', 'S\u200b', 'NA')[i%5]
        branch = ('C', 'B|C', '0001', 'বাংলা', 'NULL')[i%5]
        # Every identifier is unique within its scope, but collides across scopes.
        suffix = f"{i//5:07d}"
        claim, line = "C"+suffix, "01"
        sku = ('Café', 'Cafe\u0301', '00001','NA','NULL','A,"B"')[i%6]
        status = "HOLD" if i%71==0 else "REJECTED" if i%53==0 else "ISSUED"
        memo = "M"+suffix if status=="ISSUED" else ""
        amount = rng.randrange(1, 10**15) if i%4==0 else rng.randrange(1,999999)
        text = ("Review, \"document\"" if status!="ISSUED" else
                "Routine" if i%59==0 else "")
        if i==n-1:
            sku = 'Ω,"' + "x"*1021
            text = "é"*1024
        rows["claims"].append([supplier,branch,claim,line,sku,amount])
        rows["responses"].append([supplier,branch,claim,line,sku,"E"+suffix,
                                  status,memo,amount if status=="ISSUED" else 0,text])
        if status=="ISSUED":
            rows["postings"].append([supplier,branch,memo,"P"+suffix,amount])
    return rows

def money(value, alternate):
    # Integer cents -> exact, varied, valid decimal lexemes.
    whole,part = divmod(value,100)
    result = f"{whole}.{part:02d}"
    if alternate:
        result = "0"+result if len(str(whole)) < 13 else result
        result = result.rstrip("0").rstrip(".")
    return result

def serialize(rows, rng, alternate, wide):
    raw, mappings = {}, {}
    for t, group in rows.items():
        fields = HEAD[t]
        headers = ["Export "+f for f in fields] if wide else fields[:]
        mapping = dict(zip(fields,headers))
        if wide:
            headers.append("Operator comment")
        order = list(range(len(headers)))
        if alternate:
            rng.shuffle(order)
        output = io.StringIO(newline="")
        writer = csv.writer(output,quoting=csv.QUOTE_ALL if alternate else csv.QUOTE_MINIMAL,
                            lineterminator="\n" if alternate else "\r\n")
        writer.writerow([headers[i] for i in order])
        records = group[:]
        rng.shuffle(records)
        for row in records:
            vals = row[:]
            vals[AMOUNT[t]] = money(vals[AMOUNT[t]],alternate)
            if wide:
                vals.append('Ignored: "quoted"\r\n' + "x"*65)
            writer.writerow([vals[i] for i in order])
        raw[t] = output.getvalue().encode("utf-8-sig" if alternate else "utf-8")
        mappings[t] = mapping
        assert len(raw[t]) <= 5*1024*1024,(t,len(raw[t]))
    return raw, mappings if wide else None

def mixed(seed, n, *, cosmetic=False, wide=False):
    rng = random.Random(seed)
    before = rows_for(seed,n)
    after = {t:[r[:] for r in rows] for t,rows in before.items()}
    labels = set()
    def key(t,row):
        return tuple(row[i] for i in KEYS[t])
    def change(t,i,column,value):
        row=after[t][i]
        old=key(t,row)
        if row[column]==value:
            raise AssertionError("No-op planted edit")
        row[column]=value
        new=key(t,row)
        if old==new:
            labels.add((t,"modified",*old))
        else:
            labels.update(((t,"removed",*old),(t,"added",*new)))
    if not cosmetic:
        # Select distinct rows for each action, including a one-cent posting edit.
        i,j,k,l,m = rng.sample(range(1,n-1),5)
        change("claims",i,4,"Replacement,Ω")
        change("responses",j,9,"New, reviewed note")
        change("responses",k,5,"NEW-"+str(k))
        change("claims",l,2,"NEW-"+str(l))
        change("postings",m%len(after["postings"]),4,after["postings"][m%len(after["postings"])][4]+1)
        for p in rng.sample(range(len(after["postings"])),min(n//128,100)):
            if p != m%len(after["postings"]):
                change("postings",p,3,"NEW-P"+str(p))
    return (*serialize(before,rng,False,wide),*serialize(after,rng,True,wide),labels)

def oracle(raw_a,map_a,raw_b,map_b):
    def index(raw,mapping):
        result = {}
        for t,blob in raw.items():
            m = mapping[t] if mapping else {f:f for f in HEAD[t]}
            reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig"),newline=""))
            for row in reader:
                fields = [row[m[k]] for k in HEAD[t]]
                fields[AMOUNT[t]] = Decimal(fields[AMOUNT[t]])
                k=(t,*(fields[i] for i in KEYS[t]))
                if k in result:
                    raise AssertionError("Duplicate generated identity")
                result[k] = fields
        return result
    left,right=index(raw_a,map_a),index(raw_b,map_b)
    return {(k[0],"added" if k not in left else "removed" if k not in right else "modified",*k[1:])
            for k in left.keys()|right.keys() if left.get(k)!=right.get(k)}

def profiles(seed,name):
    if name in ("mixed","wide"):
        return mixed(seed+"/"+name,25000,wide=name=="wide")
    a,b,truth=previous.profile(seed,name)
    return a,None,b,None,truth

def cases(seed):
    for a,b,truth in previous.cases(seed,COUNT):
        yield a,None,b,None,truth
    for i in range(MIXED_COUNT):
        yield mixed(seed+"/mixed/"+str(i),48,cosmetic=i%5==0,wide=i%3==0)

def invalid(seed, n=64):
    """Late corruption, plus strict schema and byte/row boundaries."""
    data = rows_for(seed,n)
    raw,_=serialize(data,random.Random(seed),False,False)
    def replace_last(t,pos,value):
        altered={k:[r[:] for r in v] for k,v in data.items()}
        altered[t][-1][pos]=value
        if pos==AMOUNT[t]:
            # Invalid monetary strings must not go through the generator's renderer.
            bad=dict(raw)
            lines=list(csv.reader(io.StringIO(raw[t].decode(),newline="")))
            lines[-1][pos]=value
            out=io.StringIO(newline="")
            csv.writer(out).writerows(lines)
            bad[t]=out.getvalue().encode()
            return bad
        return serialize(altered,random.Random(seed),False,False)[0]
    for name,t,pos,val in (
        ("empty_required","claims",4,""),("long_text","claims",4,"x"*1025),
        ("leading_space","postings",2," M"),("embedded_control","claims",4,"x\x00y"),
        ("quoted_newline","claims",4,"x\ny"),("wrong_status","responses",6,"issued"),
        ("unicode_digits","postings",4,"１２.３４"),("exponent","claims",5,"1e3"),
        ("oversized_amount","claims",5,"10000000000000.00"),("precision","postings",4,"1.001"),
        ("zero_posting","postings",4,"0"),("empty_issued_memo","responses",7,""),
    ):
        # Ensure the last response tested for empty memo is issued.
        if name=="empty_issued_memo" and data[t][-1][6]!="ISSUED":
            continue
        yield name,replace_last(t,pos,val),None,None
    table="claims"
    rows=list(csv.reader(io.StringIO(raw[table].decode(),newline="")))
    def update(lines):
        output=io.StringIO(newline="")
        csv.writer(output).writerows(lines)
        return dict(raw,claims=output.getvalue().encode())
    yield "late_duplicate",update(rows+[rows[1]]),None,None
    yield "late_short_row",update(rows+[rows[-1][:-1]]),None,None
    yield "quote_eof",dict(raw,claims=raw[table]+b'"unclosed'),None,None
    yield "invalid_utf8",dict(raw,claims=raw[table]+b'\xff'),None,None
    yield "size_limit",dict(raw,claims=b"x"*(5*1024*1024+1)),None,None
    yield "duplicate_header",update([rows[0][:-1]+["SUPPLIER"]]+rows[1:]),None,None
    yield "bad_mapping",raw,{"claims":{}},None
    yield "bad_controls",raw,None,{t:{"rows":0,"usd":"0.00"} for t in HEAD}
    if n==25000:
        yield "row_limit",update(rows+[rows[1]]),None,None
