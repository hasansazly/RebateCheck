"""Run a local web session or produce an offline report."""
import argparse
import json
from pathlib import Path
import sys
from . import __version__, accounting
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
    verify = sub.add_parser("verify-import", help="Compare an import with independent expectations")
    verify.add_argument("folder", type=Path)
    for option in ("mapping", "controls", "expected"):
        verify.add_argument("--"+option, type=Path, required=True)
    draft = sub.add_parser("suggest", help="Suggest a mapping for three flat accounting exports")
    draft.add_argument("folder", type=Path)
    check = sub.add_parser("check",help="Compare three local exports")
    check.add_argument("--accounting", action="store_true",
                       help="Read XLSX or delimited files using a reviewed --mapping")
    check.add_argument("--largest-first", action="store_true",
                       help="List findings by absolute difference, largest first")
    memos = sub.add_parser("memos", help="Compare only responses.csv and postings.csv as JSON")
    for command in (check, memos):
        command.add_argument("folder", type=Path)
        command.add_argument("--mapping", type=Path, help="Column mapping JSON")
        command.add_argument("--controls", type=Path, help="Independent row counts and USD totals JSON")
    check.add_argument("--format",choices=("json","html","csv"),default="json")
    check.add_argument("--policy",type=Path,help="Supplier-approved routine notes JSON")
    check.add_argument("--against", type=Path, help="Trusted earlier export folder for the same period")
    check.add_argument("--against-mapping", type=Path, help="Separate JSON mapping for the earlier files")
    web = sub.add_parser("web",help="Start a single-user local browser session")
    web.add_argument("--no-open",action="store_true")
    a = parser.parse_args()
    if a.command in (None, "web"):
        from .web import serve
        serve(open_browser=not getattr(a,"no_open",False))
        return 0
    try:
        if a.command == "verify-import":
            from .validation import verify
            summary = verify(a.folder, read_config(a.mapping), read_config(a.controls),
                             read_config(a.expected))
            print(json.dumps(summary))
            return int(summary["result"] != "MATCH")
        if a.command == "suggest":
            heads = accounting.headers(accounting.read_files(a.folder))
            plan = accounting.suggest(heads)
            print(json.dumps(plan, indent=2))
            print("Draft only. Verify every field and any ignored columns before --mapping.", file=sys.stderr)
            for name, group in plan.items():
                unused = [col for col in heads[name] if col not in group.values()]
                missing = [key for key, col in group.items() if not col]
                print(json.dumps(dict(table=name, unassigned=missing, unused=unused)), file=sys.stderr)
            return 0
        mapping, controls = read_config(a.mapping), read_config(a.controls)
        if a.command == "memos":
            raw = read_files(a.folder, MEMO_TABLES)
            report = check_memos(parse_memos(raw, mapping, controls=controls))
            fmt = "json"
        else:
            read, load = (accounting.read_files, accounting.load) if a.accounting else (read_files, parse)
            if a.accounting and (mapping is None or (a.against and not a.against_mapping)):
                raise ValueError("Review suggest output first. Supply --mapping and, for an earlier batch, --against-mapping")
            batch = load(read(a.folder), mapping, controls=controls)
            reference = None
            if a.against_mapping is not None and a.against is None:
                raise ValueError("--against-mapping requires --against")
            if a.against is not None:
                if a.folder.samefile(a.against):
                    raise ValueError("Select a separate earlier export folder")
                try:
                    reference = load(read(a.against), read_config(a.against_mapping))
                except (OSError, ValueError) as exc:
                    raise ValueError(f"Reference export — {exc}") from exc
            report = reconcile(batch, read_config(a.policy), reference=reference)
            if a.largest_first:
                accounting.prioritize(report)
            fmt = a.format
        sys.stdout.buffer.write(export(report, fmt))
        return int(bool(report["exceptions"]))
    except (ValueError,OSError) as err:
        reason = "Check the local files, mapping, controls and expected findings" if a.command == "verify-import" else str(err)
        print(json.dumps({"result":"INVALID_BATCH","reason":reason}),file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
