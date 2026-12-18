"""Verify sealed 0.7.0 in its own temporary tree. Never draw or time again."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ARCHIVE = Path(__file__).resolve().parents[1] / 'archive/RebateCheck-0.7.0.zip'
SHA256 = 'f818ecf2348eae1b4eb3b30f7f044c3dbff9db79f61cb80b243c90eeadc060d7'


@contextmanager
def checkout():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError("Archived 0.7.0 ZIP changed")
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(tmp)
        yield Path(tmp)/'RebateCheck'


if __name__ == '__main__':
    with checkout() as folder:
        for module in ('benchmarks.v070', 'benchmarks.v070.history'):
            subprocess.run([sys.executable, '-B', '-E', '-m', module], cwd=folder, check=True)
