"""Create one decision record per release. Default action only replays."""
from pathlib import Path
import hashlib
import json
import secrets
import sys

from . import run

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/"benchmarks"
LOCK=HERE/"candidate.json"
DRAW=HERE/"draw.json"
RESULTS=HERE/"results.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def candidate():
    files=[*ROOT.glob("rebatecheck/*.py"),*ROOT.glob("rebatecheck/sample/*.csv"),
           ROOT/"rebatecheck/style.css",ROOT/"examples/note-policy.json",
           ROOT/"docs/PROTOCOL.md",ROOT/"docs/OPEN_COMPARISON.md",
           HERE/"protocol.py",HERE/"run.py",HERE/"freeze.py",HERE/"external.py",
           HERE/"compare.py",HERE/"__init__.py"]
    return {f.relative_to(ROOT).as_posix():digest(f) for f in sorted(files)}


def check_protocol():
    for entry in (HERE/"protocol.sha256").read_text().splitlines():
        sha,name=entry.split("  ",1)
        if sha!=digest(ROOT/name):
            raise RuntimeError("Frozen protocol mismatch")


def verify():
    check_protocol()
    stored=json.loads(LOCK.read_text())
    draw=json.loads(DRAW.read_text())
    if draw["candidate_sha256"]!=digest(LOCK) or stored["files"]!=candidate():
        raise RuntimeError("Source differs from the sealed release. Run development tools on changes.")
    return {**stored,**draw}


def once(path,record):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(record,stream,indent=2)
        stream.write("\n")


def decide():
    check_protocol()
    if any(f.exists() for f in (LOCK,DRAW,RESULTS)):
        raise RuntimeError("Existing measurement found. Never redraw a release.")
    once(LOCK,{"files":candidate()})
    once(DRAW,{"candidate_sha256":digest(LOCK),"seed":secrets.token_hex(16)})
    fixed=verify()
    outcome=run.evaluate(fixed["seed"],400)
    once(RESULTS,{"seed":fixed["seed"],**outcome})
    return outcome


def replay():
    fixed=verify()
    recorded=json.loads(RESULTS.read_text())
    current={"seed":fixed["seed"],**run.evaluate(fixed["seed"],400)}
    if current!=recorded:
        raise RuntimeError("Fresh run differs from archived counts")
    return current


if __name__=="__main__":
    if sys.argv[1:]==["--first-draw"]:
        result=decide()
    elif not sys.argv[1:]:
        result=replay()
    else:
        raise SystemExit("Use no arguments to verify the saved results.")
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["passed"] else 1)
