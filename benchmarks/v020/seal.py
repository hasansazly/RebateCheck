"""One-time provenance for 0.2.0. Existing release files are never overwritten."""
import json
import secrets
import sys

from . import study as s

LOCK = s.HERE / "candidate.json"
DRAW = s.HERE / "draw.json"
ARTIFACTS = [s.HERE / name for name in ("results.json", "timings.json", "RESULTS.sha256")]


def once(path, record):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")


def lock():
    if any(p.exists() for p in (LOCK, DRAW, *ARTIFACTS)):
        raise RuntimeError("Release already locked")
    once(LOCK, s.fingerprints())
    return s.digest(LOCK)


def draw(reviewed_digest):
    if any(p.exists() for p in (DRAW, *ARTIFACTS)):
        raise RuntimeError("Never redraw the release")
    if s.digest(LOCK) != reviewed_digest or json.loads(LOCK.read_bytes()) != s.fingerprints():
        raise RuntimeError("Review the exact candidate before drawing")
    once(DRAW, {"candidate_sha256": reviewed_digest, "seed": secrets.token_hex(16)})


if __name__ == "__main__":
    if sys.argv[1:] == ["lock"]:
        print(lock())
    elif len(sys.argv) == 3 and sys.argv[1] == "draw":
        draw(sys.argv[2])
    else:
        raise SystemExit("Use python3 -m benchmarks.v020 to replay the release")
