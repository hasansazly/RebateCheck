"""Build the optional accelerator offline with the local CPython toolchain."""
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import sysconfig

ROOT=Path(__file__).resolve().parents[1]

def build_env():
    env=dict(os.environ)
    if os.name!="nt" and "CC" not in env:
        configured=shlex.split(sysconfig.get_config_var("CC") or "cc")
        if not shutil.which(configured[0]):
            cc=shutil.which("cc")
            if not cc:
                raise RuntimeError("No C compiler found. Use the pure Python backend.")
            env["CC"]=shlex.join([cc,*configured[1:]])
            linker=shlex.split(sysconfig.get_config_var("LDSHARED") or "cc -shared")
            env.setdefault("LDSHARED",shlex.join([cc,*linker[1:]]))
    env.pop("REBATECHECK_PURE_PYTHON",None)
    return env

def main():
    subprocess.run([sys.executable,"setup.py","build_ext","--inplace","--force"],cwd=ROOT,
                   env=build_env(),check=True)
    subprocess.run([sys.executable,"-c","from rebatecheck import inputs; assert inputs._native is not None; print(inputs._native.__file__)"],
                   cwd=ROOT,check=True)

if __name__=="__main__":
    main()
