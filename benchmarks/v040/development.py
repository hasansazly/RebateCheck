"""Fixed development-only parse/match experiment; no release seed used."""
import gc
from statistics import median
import time
from rebatecheck import inputs
from . import challenge as c, history

def run(rounds=5):
    output={}
    with history.modules() as (old,_,__):
        for name in ("needle","dense","mixed","wide"):
            a,ma,b,mb,_=c.profiles(c.DEV,name)
            def parse(m):
                return m.parse(a,ma),m.parse(b,mb)
            expected=parse(old)
            actual=parse(inputs)
            assert [vars(x) for x in expected]==[vars(x) for x in actual]
            del expected,actual
            samples={"previous":[],"candidate":[]}
            for i in range(rounds):
                for key,m in (("previous",old),("candidate",inputs))[::1 if i%2==0 else -1]:
                    gc.collect()
                    start=time.perf_counter_ns()
                    result=parse(m)
                    elapsed=time.perf_counter_ns()-start
                    del result
                    samples[key].append(elapsed)
            output[name]={"samples_ns":samples,"median_ms":{k:round(median(v)/1e6,2) for k,v in samples.items()}}
            print(name,output[name],flush=True)
    return output

if __name__=="__main__":
    run()
