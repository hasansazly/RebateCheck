"""Keep the original archive and all sealed checks byte-for-byte intact."""
import hashlib
import importlib
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[2]
ARCHIVE = ROOT / 'benchmarks/archive/RebateCheck-0.9.0.zip'
SHA256 = '8b5d700550307a0e5696303b05000dd4a477b6943da7dd465bf93fcb4fec3d83'

@contextmanager
def checkout():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError('0.9.0 archive fingerprint differs')
    with tempfile.TemporaryDirectory() as directory:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(directory)
        yield Path(directory) / 'RebateCheck'

@contextmanager
def modules_at(root):
    alias="_rebatecheck090"
    spec=importlib.util.spec_from_file_location(alias,root/"rebatecheck/__init__.py",
                       submodule_search_locations=[str(root/"rebatecheck")])
    package=importlib.util.module_from_spec(spec)
    sys.modules[alias]=package
    try:
        spec.loader.exec_module(package)
        yield tuple(importlib.import_module(alias+"."+name) for name in ("inputs","changes","engine"))
    finally:
        for name in list(sys.modules):
            if name==alias or name.startswith(alias+"."):
                del sys.modules[name]

def build(root):
    subprocess.check_output([sys.executable,"tools/build_native.py"],cwd=root,stderr=subprocess.STDOUT,timeout=90)

@contextmanager
def modules(*,native=False):
    with checkout() as root:
        if native: build(root)
        with modules_at(root) as result:
            yield result

def run(*args):
    with checkout() as root:
        return subprocess.check_output([sys.executable,'-B','-E',*args],cwd=root,stderr=subprocess.STDOUT,timeout=300,text=True)

if __name__ == '__main__':
    print(run("-m", "benchmarks.v090"),end="")
    print(run("-m", "benchmarks.v090", "replay"),end="")
