"""Use the frozen generator to compare unit-level findings."""
from . import protocol as p
from rebatecheck import inputs,engine


def keys(report):
    stages={"request_vs_issued":"claim", "issued_vs_posted":"memo"}
    found={(stages[r["stage"]],*r["key"]) for r in report["exceptions"]}
    if len(found)!=len(report["exceptions"]):
        raise ValueError("Duplicate findings")
    return found


def evaluate(seed,count):
    expected={}
    methods={mode:{} for mode in (*p.MODES,"candidate")}
    rows=0
    for i,(data,truth) in enumerate(p.cases(seed,count)):
        expected[i]=truth
        rows+=sum(map(len,data.values()))
        for mode in p.MODES:
            methods[mode][i]=p.reference(data,mode)
        batch=inputs.parse(p.raw_files(data))
        methods["candidate"][i]=keys(engine.reconcile(batch,p.APPROVALS))

    def subset(items,kind):
        return {i:{x for x in found if x[0]==kind} for i,found in items.items()}

    scores={m:p.score(expected,results) for m,results in methods.items()}
    phases={kind:{m:p.score(subset(expected,kind),subset(results,kind))
                  for m,results in methods.items()} for kind in ("claim","memo")}
    return dict(batches=len(expected),records=rows,clean=sum(not x for x in expected.values()),
                scores=scores,phases=phases,passed=p.passed(scores))


if __name__=="__main__":
    import json
    print(json.dumps(evaluate(p.DEV,80), indent=2))
