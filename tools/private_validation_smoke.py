"""Exercise local verification with fictional data; accept no input paths."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "examples" / "accounting"
LABEL = "private-smoke-do-not-echo"


def write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file()}


def run(folder, expected_code, expected_json):
    before = snapshot(folder)
    cmd = [sys.executable, "-B", "-m", "rebatecheck", "verify-import", folder,
           "--mapping", folder / "mapping.json", "--controls", folder / "controls.json",
           "--expected", folder / "expected.json"]
    result = subprocess.run(cmd, cwd=ROOT, capture_output=True, timeout=30,
                            env={**os.environ, "PYTHONUTF8": "1"})
    if result.returncode != expected_code:
        raise RuntimeError("Verification returned the wrong exit code.")
    output, quiet = ((result.stdout, result.stderr) if expected_code < 2
                     else (result.stderr, result.stdout))
    if quiet or LABEL.encode() in output or json.loads(output) != expected_json:
        raise RuntimeError("Verification did not emit only the expected aggregate response.")
    if snapshot(folder) != before:
        raise RuntimeError("Verification modified or created a file in the input directory.")


def main():
    with tempfile.TemporaryDirectory(prefix=LABEL + " ") as temp:
        folder = Path(temp)
        for name in ("claims.xlsx", "responses.tsv", "postings.xlsx", "mapping.json"):
            shutil.copy2(FIXTURES / name, folder / name)
        expected = json.loads((FIXTURES / "expected.json").read_text(encoding="utf-8"))
        controls = json.loads((FIXTURES.parent / "controls.json").read_text(encoding="utf-8"))
        write(folder / "expected.json", expected)
        write(folder / "controls.json", controls)
        run(folder, 0, dict(result="MATCH", expected=3, actual=3, missing=0, unexpected=0))

        changes = deepcopy(expected)
        changes["findings"][0]["source_records"] = [LABEL]
        write(folder / "expected.json", changes)
        run(folder, 1, dict(result="MISMATCH", expected=3, actual=3, missing=1, unexpected=1))

        changes = deepcopy(expected)
        changes["findings"][0]["left_usd"] = "200.01"
        changes["findings"][0]["left_minus_right_usd"] = "200.01"
        write(folder / "expected.json", changes)
        run(folder, 1, dict(result="MISMATCH", expected=3, actual=3, missing=1, unexpected=1))

        write(folder / "expected.json", expected)
        controls["claims"]["usd"] = "3300.01"
        write(folder / "controls.json", controls)
        run(folder, 2, dict(result="INVALID_BATCH",
                            reason="Check the local files, mapping, controls and expected findings"))
    print("Fictional private validation: 4 cases passed; aggregate output only; inputs unchanged.")


if __name__ == "__main__":
    main()
