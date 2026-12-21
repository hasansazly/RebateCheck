"""Verify and replay the immutable v0.10.0 GitHub release archive in isolation."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

SHA256 = "7090805dae06090d4535a94aaa9499bfabe8752aae198c7cf9cf8bb85e79c820"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="Exact RebateCheck_Project_0.10.0.zip release asset")
    parser.add_argument("--replay", action="store_true", help="Regenerate independent answers too")
    args = parser.parse_args()
    with args.archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise SystemExit("0.10.0 archive SHA-256 mismatch; refusing extraction")
        stream.seek(0)
        with tempfile.TemporaryDirectory() as directory:
            with zipfile.ZipFile(stream) as z:
                z.extractall(directory)
            root = Path(directory) / "RebateCheck"
            cmd = [sys.executable, "-B", "-E", "-m", "benchmarks.v0100"]
            subprocess.run(cmd, cwd=root, check=True)
            if args.replay:
                subprocess.run(cmd + ["replay"], cwd=root, check=True)


if __name__ == "__main__":
    main()
