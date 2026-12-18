"""Private candidate lock and single-draw guard. Normal testing only reads it."""
import hashlib
import json
import secrets
import sys

from .challenge import ROOT, HERE

LOCK = HERE / "candidate.json"
DRAW = HERE / "draw.json"
EVIDENCE = [HERE / name for name in ("results.json","timings.json","RESULTS.sha256")]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_list(file, root=ROOT):
    for line in file.read_text().splitlines():
        sha, name = line.split("  ")
        if digest(root/name) != sha:
            raise RuntimeError(f"Historical or study digest differs for {name}")


def fingerprints():
    original = ROOT/"benchmarks/original"
    verify_list(original/"SHA256SUMS", original)
    for path in ("benchmarks/protocol.sha256", "benchmarks/RESULTS.sha256",
                 "benchmarks/v020/protocol.sha256", "benchmarks/v020/RESULTS.sha256",
                 "benchmarks/v030/protocol.sha256"):
        verify_list(ROOT/path)
    paths = [ROOT/"pyproject.toml", ROOT/"docs/STUDY_030.md", ROOT/"docs/STUDY_020.md",
             ROOT/"docs/PROTOCOL.md", ROOT/"docs/OPEN_COMPARISON.md"]
    for folder in ("benchmarks", "rebatecheck", "tools", "tests", "examples"):
        paths.extend(p for p in (ROOT/folder).rglob("*") if p.is_file()
                     and p not in [LOCK,DRAW,*EVIDENCE] and "__pycache__" not in p.parts
                     and not p.name.startswith("."))
    return {p.relative_to(ROOT).as_posix():digest(p) for p in sorted(paths)}


def create(path, contents):
    with path.open("x",encoding="utf-8") as f:
        json.dump(contents,f,indent=2)
        f.write("\n")


def lock():
    if any(path.exists() for path in (LOCK,DRAW,*EVIDENCE)):
        raise RuntimeError("Already locked")
    create(LOCK, fingerprints())
    return digest(LOCK)


def check(reviewed):
    if digest(LOCK) != reviewed or fingerprints() != json.loads(LOCK.read_bytes()):
        raise RuntimeError("The locked candidate differs from the reviewed files")


def draw(reviewed):
    if any(path.exists() for path in (DRAW,*EVIDENCE)):
        raise RuntimeError("Never redraw this release")
    check(reviewed)
    # Take the exclusive file handle before touching the random source.
    with DRAW.open("x",encoding="utf-8") as stream:
        json.dump({"candidate_sha256":reviewed, "seed":secrets.token_hex(16)},stream,indent=2)
        stream.write("\n")


def locked_seed():
    record = json.loads(DRAW.read_bytes())
    check(record["candidate_sha256"])
    seed = record["seed"]
    if len(seed) != 32 or len(bytes.fromhex(seed)) != 16:
        raise RuntimeError("Invalid seed")
    return seed


if __name__ == "__main__":
    if sys.argv[1:] == ["lock"]:
        print(lock())
    elif len(sys.argv) == 3 and sys.argv[1] == "draw":
        draw(sys.argv[2])
    else:
        raise SystemExit("Use python3 -m benchmarks.v030 for verification")
