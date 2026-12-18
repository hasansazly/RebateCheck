"""Run a local web session or produce an offline report."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__
from .engine import check_memos, reconcile
from .inputs import config, MAX_CONFIG, MEMO_TABLES, parse, parse_memos, read_files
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
    memos = sub.add_parser("memos", help="Compare only responses.csv and postings.csv as JSON")
    for command in (check, memos):
        command.add_argument("folder", type=Path)
        command.add_argument("--mapping", type=Path, help="Column mapping JSON")
        command.add_argument("--controls", type=Path, help="Independent row counts and USD totals JSON")
    check.add_argument("--format",choices=("json","html","csv"),default="json")
    check.add_argument("--policy",type=Path,help="Supplier-approved routine notes JSON")
    web = sub.add_parser("web",help="Start a single-user local browser session")
    web.add_argument("--no-open",action="store_true")
    a = parser.parse_args()
    if a.command in (None, "web"):
        from .web import serve
        serve(open_browser=not getattr(a,"no_open",False))
        return 0
    try:
        mapping, controls = read_config(a.mapping), read_config(a.controls)
        if a.command == "memos":
            raw = read_files(a.folder, MEMO_TABLES)
            report = check_memos(parse_memos(raw, mapping, controls=controls))
            fmt = "json"
        else:
            batch = parse(read_files(a.folder), mapping, controls=controls)
            report = reconcile(batch, read_config(a.policy))
            fmt = a.format
        sys.stdout.buffer.write(export(report, fmt))
        return int(bool(report["exceptions"]))
    except (ValueError,OSError) as err:
        print(json.dumps({"result":"INVALID_BATCH","reason":str(err)}),file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
