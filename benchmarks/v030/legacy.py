"""Rebuild the exact 0.2.0 tree in isolation, including its 0.1.0 verifier."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def restore(folder):
    files = json.loads((ROOT / "benchmarks/v020/candidate.json").read_bytes())
    for version in ("benchmarks", "benchmarks/v020"):
        for line in (ROOT / version / "RESULTS.sha256").read_text().splitlines():
            sha, name = line.split("  ")
            files[name] = sha
    for name in ("benchmarks/protocol.sha256", "docs/PROTOCOL.md", "docs/OPEN_COMPARISON.md"):
        files[name] = None  # The inner verifier checks these.
    for name, sha in files.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("Unsafe historical path")
        source = ROOT / name
        if (name.startswith("rebatecheck/") and name.endswith(".py")) or name == "pyproject.toml":
            source = HERE / "previous" / source.name
        blob = source.read_bytes()
        if sha is not None and hashlib.sha256(blob).hexdigest() != sha:
            raise RuntimeError(f"0.2.0 fingerprint mismatch for {name}")
        target = folder / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(blob)


def replay():
    with tempfile.TemporaryDirectory() as tmp:
        restore(Path(tmp))
        out = subprocess.check_output([sys.executable, "-B", "-E", "-m", "benchmarks.v020"],
                                      cwd=tmp, timeout=120)
        return json.loads(out)


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
