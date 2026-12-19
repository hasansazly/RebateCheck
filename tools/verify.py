"""Run each prompt's test suite, in order, stopping at the first failure."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

STAGES = 27
ROOT=Path(__file__).resolve().parents[1]


def commands(text):
    blocks=re.split(r"^### Prompt ",text,flags=re.M)[1:]
    if len(blocks)!=STAGES:
        raise ValueError(f"Expected {STAGES} ordered prompts")
    result=[]
    for n,block in enumerate(blocks,1):
        matches=re.findall(fr"^    python3 -m unittest -v (tests\.test_{n:02}_[a-z]+)$",block,re.M)
        if (len(matches)!=1 or not block.startswith(f"{n:02} · ") or
                re.findall(r"^([1-4])\. ",block,re.M)!=list("1234") or
                (n>1 and f"Prompt {n-1:02} verified" not in block) or
                "Save before proceeding" not in block):
            raise ValueError(f"Missing or inconsistent acceptance instructions at {n:02}")
        result.append(matches[0])
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--through",type=int,choices=range(1,STAGES+1),default=STAGES)
    through=p.parse_args().through
    modules=commands((ROOT/"docs/PROMPTS.md").read_text(encoding="utf-8"))
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}
    tests=0
    for number,module in enumerate(modules[:through],1):
        result=subprocess.run([sys.executable,"-B","-m","unittest","-v",module],
                              cwd=ROOT,env=env,text=True,capture_output=True)
        log=result.stdout+result.stderr
        count=re.search(r"Ran (\d+) test",log)
        if result.returncode or not count or int(count[1])<1 or "skipped=" in log or "expected failures=" in log:
            print(log,file=sys.stderr)
            raise SystemExit(f"Verification stopped at prompt {number:02}")
        tests+=int(count[1])
        print(f"PASS {number:02}  {module}  ({count[1]} checks)",flush=True)
    print(f"{through} prompt suites passed, {tests} checks.")


if __name__=="__main__":
    main()
