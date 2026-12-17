"""Run the immutable 0.1.0 verifier against the exact source it fingerprinted."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "benchmarks/v010"


def restore(folder):
    manifests = ("candidate.json", "draw.json", "results.json", "protocol.sha256")
    frozen = json.loads((ROOT / "benchmarks/candidate.json").read_bytes())["files"]
    for path in [*frozen, *("benchmarks/" + x for x in manifests)]:
        if Path(path).is_absolute() or ".." in Path(path).parts:
            raise ValueError("Invalid historical path")
        source = ROOT / path
        if path.startswith("rebatecheck/") and path.endswith(".py"):
            source = ARCHIVE / source.name
        blob = source.read_bytes()
        if path in frozen and hashlib.sha256(blob).hexdigest() != frozen[path]:
            raise ValueError(f"Historical fingerprint mismatch for {path}")
        destination = folder / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(blob)


def _run(action):
    with tempfile.TemporaryDirectory() as tmp:
        restore(Path(tmp))
        output = subprocess.check_output(
            [sys.executable, "-B", "-c",
             f"import json, benchmarks.freeze as frozen; print(json.dumps(frozen.{action}()))"],
            cwd=tmp, timeout=60,
        )
        return json.loads(output)


def verify():
    return _run("verify")


def replay():
    return _run("replay")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Only replay is supported")
    print(json.dumps(replay(), indent=2))
