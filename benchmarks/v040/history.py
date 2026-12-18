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
ARCHIVE = ROOT / 'benchmarks/archive/RebateCheck-0.3.0.zip'
SHA256 = 'a0afcb6cb63a08c85bb1842a1f06c94130ae027843dd64859a8e12ee6f6f26a5'

@contextmanager
def checkout():
    if hashlib.sha256(ARCHIVE.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError('0.3.0 archive fingerprint differs')
    with tempfile.TemporaryDirectory() as directory:
        with zipfile.ZipFile(ARCHIVE) as z:
            z.extractall(directory)
        yield Path(directory) / 'RebateCheck'

@contextmanager
def modules():
    """Load old modules under a separate package name; no live-code imports."""
    alias = '_rebatecheck030'
    with checkout() as root:
        spec = importlib.util.spec_from_file_location(alias, root/'rebatecheck/__init__.py',
                        submodule_search_locations=[str(root/'rebatecheck')])
        package = importlib.util.module_from_spec(spec)
        sys.modules[alias] = package
        try:
            spec.loader.exec_module(package)
            yield tuple(importlib.import_module(alias+'.'+name) for name in ('inputs','changes','engine'))
        finally:
            for name in list(sys.modules):
                if name == alias or name.startswith(alias+'.'):
                    del sys.modules[name]

def run(*args):
    with checkout() as root:
        return subprocess.check_output([sys.executable,'-B','-E',*args],cwd=root,stderr=subprocess.STDOUT,timeout=180,text=True)

if __name__ == '__main__':
    for module in ('benchmarks.history','benchmarks.v030.legacy','benchmarks.v030'):
        print(run('-m',module),end='')
