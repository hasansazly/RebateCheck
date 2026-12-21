"""Build source-distribution wheels and verify isolated native/pure installs."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, help="Save verified build artifacts to an empty directory")
    args = parser.parse_args()
    destination = args.outdir.resolve() if args.outdir else None
    if destination is not None and destination.exists() and (
            not destination.is_dir() or any(destination.iterdir())):
        parser.error("--outdir must be absent or empty")
    with (ROOT / "pyproject.toml").open("rb") as project:
        expected_version = tomllib.load(project)["project"]["version"]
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
        artifacts = [sdist]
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
            artifacts.append(wheel)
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
            if run([cli, "--version"], work, env).decode().strip() != expected_version:
                raise RuntimeError("Installed CLI version differs from project metadata")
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
            run([child, "-I", "-c", r"""
import csv
import io
from unittest.mock import patch
from rebatecheck import inputs
from rebatecheck.changes import changed_csv_keys

def postings(change):
    data = io.StringIO(newline="")
    writer = csv.writer(data)
    writer.writerow(inputs.FIELDS["postings"])
    for i in range(4300):
        writer.writerow(["A", "NE", "Memo" * 10, str(i),
                         "1.01" if i == 1300 and change else "1.00"])
    return data.getvalue().encode("utf-8")

base = {"claims": b"supplier,branch,claim,line,sku,requested_usd\nA,NE,C,01,SKU,1.00\n",
        "responses": (",".join(inputs.FIELDS["responses"]) + "\n").encode("utf-8")}
args = ({**base, "postings": postings(False)}, None,
        {**base, "postings": postings(True)}, None)
expected = {("postings", "modified", "A", "NE", "1300")}
if inputs._native is None:
    assert changed_csv_keys(*args) == expected
else:
    seen = []
    original = inputs._native._posting_compare
    def observed(*args):
        result = original(*args)
        seen.append(result is not None)
        return result
    with patch.object(inputs._native, "_posting_compare", observed):
        assert changed_csv_keys(*args) == expected
    assert seen == [True], "Installed native matcher did not run"
"""], work, env)
            print(f"{mode}: source distribution, isolated wheel, CLI and server demos, and changed-key parity passed")
        if outputs["pure"] != outputs["native"]:
            raise RuntimeError("Demo reports differ between backends")
        if destination is not None:
            destination.mkdir(parents=True, exist_ok=True)
            for artifact in artifacts:
                shutil.copy2(artifact, destination / artifact.name)


if __name__ == "__main__":
    main()
