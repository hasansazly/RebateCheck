"""Score two real submissions against independently reviewed keys."""
import argparse
import json
import math
from pathlib import Path
import statistics

from .protocol import score


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError(f"Duplicate ID in {path}")
        return obj
    return json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique)


def clean_id(x):
    return isinstance(x,str) and bool(x.strip()) and x==x.strip()


def parse_predictions(manifest, submission):
    if (not isinstance(manifest,list) or not manifest or not all(map(clean_id,manifest)) or
            len(manifest)!=len(set(manifest))):
        raise ValueError("Use a nonempty list of unique batch IDs")
    if not isinstance(submission,dict) or set(submission)!=set(manifest):
        raise ValueError("Submissions must cover every manifest batch, including clean batches")
    predictions={}
    for batch,obj in submission.items():
        if (not isinstance(obj,dict) or set(obj)-{"minutes","findings"} or
                not isinstance(obj.get("findings"),list)):
            raise ValueError(f"Invalid submission in {batch}")
        if "minutes" in obj:
            n=obj["minutes"]
            if type(n) not in (int,float) or not math.isfinite(n) or n<0:
                raise ValueError(f"Invalid time in {batch}")
        findings=predictions[batch]=set()
        for key in obj["findings"]:
            if (not isinstance(key,list) or not key or not all(map(clean_id,key)) or
                    len(key)!={"claim":5,"memo":4}.get(key[0]) or tuple(key) in findings):
                raise ValueError(f"Malformed or duplicate key in {batch}")
            findings.add(tuple(key))
    return predictions


def compare(manifest,truth,current,challenger):
    expected=parse_predictions(manifest,truth)
    report={"completed_batches":len(manifest),"coverage":1.0}
    def subset(rows,phase):
        return {k:{x for x in v if x[0]==phase} for k,v in rows.items()}
    for label,sub in (("current",current),("challenger",challenger)):
        pred=parse_predictions(manifest,sub)
        metrics=report[label]={"all":score(expected,pred)}
        for phase in ("claim","memo"):
            metrics[phase]=score(subset(expected,phase),subset(pred,phase))
        received=[d["minutes"] for d in sub.values() if "minutes" in d]
        if received:
            if len(received)!=len(manifest):
                raise ValueError("Provide time for all batches or none")
            metrics["minutes_total"]=sum(received)
    if ("minutes_total" in report["current"])!=("minutes_total" in report["challenger"]):
        raise ValueError("Provide timing for both sides or neither")
    if "minutes_total" in report["current"]:
        report["paired_median_minutes_saved"]=statistics.median(
            current[k]["minutes"]-challenger[k]["minutes"] for k in manifest)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","truth","current","challenger"):
        parser.add_argument(name,type=Path)
    try:
        args=parser.parse_args()
        result=compare(*(read(p) for p in vars(args).values()))
    except (ValueError,OSError,OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
