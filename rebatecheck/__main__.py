"""Run a local web session or produce an offline report."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__
from .engine import reconcile
from .inputs import config, MAX_CONFIG, parse, read_files
from .reports import export


def read_config(path):
    if path is not None:
        with path.open("rb") as f:
            return config(f.read(MAX_CONFIG+1))
    return None


def main():
    parser = argparse.ArgumentParser(prog="rebatecheck",description=__doc__)
    parser.add_argument("--version",action="version",version=__version__)
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check",help="Compare three local CSV files")
    check.add_argument("folder",type=Path)
    check.add_argument("--format",choices=("json","html","csv"),default="json")
    check.add_argument("--mapping",type=Path,help="Column mapping JSON")
    check.add_argument("--policy",type=Path,help="Supplier-approved routine notes JSON")
    check.add_argument("--controls", type=Path, help="Independent row counts and USD totals JSON")
    web = sub.add_parser("web",help="Start a single-user local browser session")
    web.add_argument("--no-open",action="store_true")
    a = parser.parse_args()
    if a.command != "check":
        from .web import serve
        serve(open_browser=not getattr(a,"no_open",False))
        return 0
    try:
        batch = parse(read_files(a.folder), read_config(a.mapping), controls=read_config(a.controls))
        report = reconcile(batch,read_config(a.policy))
        sys.stdout.buffer.write(export(report,a.format))
        return int(bool(report["exceptions"]))
    except (ValueError,OSError) as err:
        print(json.dumps({"result":"INVALID_BATCH","reason":str(err)}),file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
