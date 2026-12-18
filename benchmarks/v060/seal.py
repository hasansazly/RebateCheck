"""Exclusive lock/draw; preserve original evidence and reject any mismatch."""
import hashlib
import json
from pathlib import Path
import secrets
import sys
from .history import ROOT, ARCHIVE, SHA256

HERE=Path(__file__).resolve().parent
LOCK=HERE/"candidate.json"
DRAW=HERE/"draw.json"
EVIDENCE=(HERE/"results.json",HERE/"timings.json",HERE/"RESULTS.sha256")
EXCLUDED={LOCK,DRAW,*EVIDENCE}
PARTIALS=HERE/"partials"

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def once(path,value):
    with path.open("x",encoding="utf-8") as stream:
        json.dump(value,stream,indent=2,ensure_ascii=True)
        stream.write("\n")

def fingerprints():
    if sha(ARCHIVE)!=SHA256:
        raise RuntimeError("Historical ZIP changed")
    for line in (HERE/"protocol.sha256").read_text().splitlines():
        digest,name=line.split("  ")
        if sha(ROOT/name)!=digest:
            raise RuntimeError("Frozen protocol changed: "+name)
    files=[ROOT/p for p in ("MANIFEST.in","setup.py","pyproject.toml","README.md","AGENTS.md","docs/PROMPTS.md","docs/STUDY_060.md",
                            "docs/SOURCE_REVIEW_060.md")]
    for folder in ("benchmarks","rebatecheck","tests","tools","examples",".github"):
        files.extend(p for p in (ROOT/folder).rglob("*") if p.is_file() and p not in EXCLUDED
                     and "__pycache__" not in p.parts and PARTIALS not in p.parents
                     and p.suffix not in (".so",".pyd",".dylib",".pyc") and not p.name.startswith("."))
    return {p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)}

def lock():
    if any(p.exists() for p in EXCLUDED) or PARTIALS.exists():
        raise RuntimeError("Already locked or drawn")
    once(LOCK,fingerprints())
    return sha(LOCK)

def check(reviewed):
    if sha(LOCK)!=reviewed or fingerprints()!=json.loads(LOCK.read_bytes()):
        raise RuntimeError("Candidate fingerprint mismatch")

def draw(reviewed):
    if any(p.exists() for p in (DRAW,*EVIDENCE)) or PARTIALS.exists():
        raise RuntimeError("Never redraw")
    check(reviewed)
    with DRAW.open("x",encoding="utf-8") as stream:
        json.dump({"candidate_sha256":reviewed,"seed":secrets.token_hex(16)},stream,indent=2)
        stream.write("\n")

def seed():
    record=json.loads(DRAW.read_bytes())
    check(record["candidate_sha256"])
    if len(bytes.fromhex(record["seed"]))!=16:
        raise RuntimeError("Invalid release seed")
    return record["seed"]

if __name__=="__main__":
    if sys.argv[1:]==["lock"]:
        print(lock())
    elif len(sys.argv)==3 and sys.argv[1]=="draw":
        draw(sys.argv[2])
    else:
        raise SystemExit("Use lock or draw <reviewed-manifest-digest>")
