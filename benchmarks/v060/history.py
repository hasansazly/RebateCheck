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
ARCHIVE = ROOT / 'benchmarks/archive/RebateCheck-0.5.0.zip'
SHA256 = 'f1bff053249538e601f0fe2ff8f96d6766a97d86ca8ba6056a97e37392374678'

@contextmanager
def checkout():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError('0.5.0 archive fingerprint differs')
    with tempfile.TemporaryDirectory() as directory:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(directory)
        yield Path(directory) / 'RebateCheck'

@contextmanager
def modules_at(root):
    alias="_rebatecheck050"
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
    for module in ("benchmarks.v050.history","benchmarks.v050"):
        print(run('-m',module),end='')
