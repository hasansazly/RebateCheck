"""Fresh report-heavy synthetic exports, independently planted changed keys."""
import random
from benchmarks.v060 import challenge as prev
from benchmarks.v040 import challenge as csvgen

DEV="full-report-dev-070"
NEW_COUNT=120
PROFILES=prev.PROFILES+("report_storm",)
TIMED=("tiny","medium","dense","needle","wide","hostile","report_storm")
HEAD,KEYS,AMOUNT=prev.HEAD,prev.KEYS,prev.AMOUNT
oracle,controls,invalid=prev.oracle,prev.controls,prev.invalid
APPROVALS={"A":["Routine"],"B":["Routine"]}
# All identifiers are scoped; no identity tuple concatenation or coercion.

def storm(seed,n,*,cosmetic=False):
    rng=random.Random(seed)
    earlier={t:[] for t in HEAD}
    for i in range(n):
        supplier=("A","B","A|B","A","C")[i%5]
        branch=("C","C","C","B|C","Ω")[i%5]
        claim="C"+str(i//5).zfill(5)
        line="01"
        sku=("001","NA","Café",'X,"Y"')[i%4]
        amount=rng.randrange(100,10**15 if i%11==0 else 50000)
        ref=[supplier,branch,claim,line,sku]
        if i%13!=0: earlier["claims"].append(ref+[amount])
        if i%11==0: continue
        event="E"+str(i//5).zfill(5)
        memo="M"+str(i//5).zfill(5)
        if i%7==0:
            earlier["responses"].append(ref+[event,"HOLD","",0,"Check documents"])
            continue
        if i%7==1:
            earlier["responses"].append(ref+[event,"REJECTED","",0,"Ineligible"])
            continue
        issued=amount+(1 if i%3==0 else -1 if i%3==1 else 0)
        response=ref[:]
        if i%4==0: response[4]="Replacement"
        reason="Routine" if i%4==1 else "Verify reason" if i%4==2 else ""
        if i%9==0:
            split=issued//2
            earlier["responses"].append(response+[event+"-a","ISSUED",memo,split,reason])
            earlier["responses"].append(response+[event+"-b","ISSUED",memo,issued-split,reason])
        else: earlier["responses"].append(response+[event,"ISSUED",memo,issued,reason])
        if i%5!=0:
            posted=issued+(1 if i%5==1 else -1 if i%5==2 else 0)
            earlier["postings"].append([supplier,branch,memo,"P"+str(i//5).zfill(5),posted])
        if i%17==0:
            earlier["postings"].append([supplier,branch,"ORPHAN-"+memo,"Extra-"+event,1])
    later={t:[row[:] for row in rows] for t,rows in earlier.items()}
    expected=set()
    def key(t,row):return tuple(row[j] for j in KEYS[t])
    if not cosmetic:
        for t in HEAD:
            rows=later[t]
            # At least one planted change per nonempty table. Edit distinct rows.
            for j in rng.sample(range(len(rows)),max(1,len(rows)//6)):
                row=rows[j];k=key(t,row)
                if t=="responses":
                    if row[6]=="ISSUED": row[8]+=1
                    else: row[9]+=" updated"
                else: row[AMOUNT[t]]+=1
                expected.add((t,"modified",*k))
        # True addition/deletion with explicit labels in separate records.
        removed=later["postings"].pop()
        rk=key("postings",removed)
        expected.discard(("postings","modified",*rk))
        expected.add(("postings","removed",*rk))
        new=["Z","B","MissingMemo","NewPosting",1]
        later["postings"].append(new);expected.add(("postings","added",*key("postings",new)))
    return (*csvgen.serialize(earlier,rng,False,False),*csvgen.serialize(later,rng,True,False),expected)

def cases(seed):
    yield from prev.cases(seed)
    for i in range(NEW_COUNT): yield storm(f"{seed}/storm/{i}",96,cosmetic=i%5==0)

def profiles(seed,name):
    if name=="report_storm": return storm(seed+"/storm",25000)
    return prev.profiles(seed,name)
