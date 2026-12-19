"""Build source-distribution wheels and verify isolated native/pure installs."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import zipfile

from build_native import build_env as compiler_environment

ROOT = Path(__file__).resolve().parents[1]


def run(args, cwd, env, expected=0):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=180)
    if result.returncode != expected:
        raise RuntimeError(f"{result.returncode} != {expected}: {args}\n"
                           + (result.stdout + result.stderr).decode("utf-8", "replace"))
    return result.stdout


def main():
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONHOME", "PYTHONPATH", "REBATECHECK_PURE_PYTHON")}
    env.update(PIP_NO_INDEX="1", PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONUTF8="1")
    py = sys.executable
    with TemporaryDirectory(prefix="rebatecheck package smoke ") as temp:
        work = Path(temp)
        run([py, "-m", "build", "--sdist", "--no-isolation", "--outdir", work],
            ROOT, env)
        (sdist,) = work.glob("*.tar.gz")
        outputs = {}
        for mode in ("pure", "native"):
            target = work / mode
            target.mkdir()
            build_env = {**env, "REBATECHECK_PURE_PYTHON": "1" if mode == "pure" else "0"}
            if mode == "native":
                toolchain = compiler_environment()
                build_env.update({k: toolchain[k] for k in ("CC", "LDSHARED") if k in toolchain})
            run([py, "-m", "pip", "wheel", "--no-build-isolation", "--no-deps",
                 "--wheel-dir", target, sdist], work, build_env)
            (wheel,) = target.glob("*.whl")
            with zipfile.ZipFile(wheel) as archive:
                if archive.testzip() is not None:
                    raise RuntimeError("Corrupt wheel")
                packaged_native = any(name.startswith("rebatecheck/_native")
                                      and name.endswith((".so", ".pyd")) for name in archive.namelist())
                if packaged_native != (mode == "native"):
                    raise RuntimeError(f"Unexpected extension payload in {mode} wheel")
            install = target / "isolated install"
            run([py, "-m", "venv", "--without-pip", install], work, env)
            scripts = install / ("Scripts" if os.name == "nt" else "bin")
            child = scripts / ("python.exe" if os.name == "nt" else "python")
            cli = scripts / ("rebatecheck.exe" if os.name == "nt" else "rebatecheck")
            run([py, "-m", "pip", "--python", child, "install", "--no-deps", wheel], work, env)
            package = run([child, "-I", "-c",
                           "from pathlib import Path; import sys; from rebatecheck import inputs; "
                           "assert (inputs._native is not None) == (sys.argv[1] == 'native'); "
                           "print(Path(inputs.__file__).parent / 'sample')", mode], work, env)
            sample = Path(package.decode("utf-8").strip()).resolve()
            if not sample.is_relative_to(install.resolve()):
                raise RuntimeError("Package did not load from the isolated install")
            raw = run([cli, "check", sample], work, env, expected=1)
            if len(json.loads(raw)["exceptions"]) != 3:
                raise RuntimeError("Bundled CLI demo did not produce three findings")
            outputs[mode] = json.loads(raw)
            run([child, "-I", "-c",
                 "from rebatecheck.web import Session; s=Session(); "
                 "code,html=s.change('/demo', {'version':s.version}); "
                 "assert code == 200 and 'Short credit' in html; "
                 "code,html=s.change('/cent', {'version':s.version}); "
                 "assert code == 200 and 'P1' in html and 'P2' in html"], work, env)
            print(f"{mode}: source distribution, isolated wheel, CLI and server demos passed")
        if outputs["pure"] != outputs["native"]:
            raise RuntimeError("Demo reports differ between backends")


if __name__ == "__main__":
    main()
