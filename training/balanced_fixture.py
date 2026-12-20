"""Generate fictional balanced exports and a separate planted answer key."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import random

HEAD = {
    "claims": "supplier branch claim line sku requested_usd".split(),
    "responses": "supplier branch claim line sku event status memo issued_usd reason".split(),
    "postings": "supplier branch memo posting posted_usd".split(),
}
IDENTITY = {"claims": (0, 1, 2, 3), "responses": (0, 1, 5), "postings": (0, 1, 3)}
AMOUNT = {"claims": 5, "responses": 8, "postings": 4}
OPS = {"claims": ("modified", "modified", "rekey", "", "", ""),
       "responses": ("modified", "modified", "rekey", "modified", "modified", ""),
       "postings": ("modified", "modified", "rekey", "", "", "")}


def key(table, row):
    return tuple(row[i] for i in IDENTITY[table])


def special(current):
    tables = {t: [] for t in HEAD}
    for i, (supplier, branch) in enumerate(
            [("A", "N"), ("A", "S"), ("B", "N"), ("B", "S"), ("C", "N"), ("Café", "Ō")]):
        changed_id = current and i == 2
        claim = "0008" if changed_id else "0007"
        event, posting = ("0002", "010") if changed_id else ("0001", "009")
        memo = "0003"
        sku = 'Valve, "blue"'
        cents = (80000, 70000, 25000, 10000, 10000, 50000)[i]
        if current and i < 2:
            cents += (1, -1)[i]
        hold = (i == 4 if current else i == 3)
        prefix = [supplier, branch, claim, "01", sku]
        tables["claims"].append(prefix + [cents])
        tables["responses"].append(prefix + [event, "HOLD" if hold else "ISSUED",
                                          "" if hold else memo, 0 if hold else cents,
                                          'Hold, "verify"' if hold else ''])
        tables["postings"].append([supplier, branch, memo, posting, cents])
    return tables


def write_table(root, table, side, rows, seed):
    current = side == "current"
    order = list(range(len(rows)))
    random.Random(f"{seed}/{table}/{side}").shuffle(order)
    indices = list(range(len(HEAD[table])))
    if current:
        indices.reverse()
    out = root / side / f"{table}.csv"
    with out.open("w", encoding="utf-8-sig" if current else "utf-8", newline="") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_ALL if current else csv.QUOTE_MINIMAL,
                            lineterminator="\r\n" if current else "\n")
        writer.writerow([HEAD[table][i] for i in indices])
        for j in order:
            row = rows[j].copy()
            amount = row[AMOUNT[table]]
            dollars, cents = divmod(amount, 100)
            row[AMOUNT[table]] = f"{dollars:08}.{cents:02}" if current else f"{dollars}.{cents:02}"
            writer.writerow([row[i] for i in indices])
    if out.stat().st_size > 5 * 1024 * 1024:
        raise ValueError("Generated CSV exceeds the current app limit.")
    with out.open(encoding="utf-8-sig", newline="") as f:
        observed = list(csv.DictReader(f))
    assert len(observed) == len(order)
    total = sum((Decimal(r[HEAD[table][AMOUNT[table]]]) for r in observed), Decimal(0))
    intended = Decimal(sum(row[AMOUNT[table]] for row in rows)) / 100
    assert total == intended
    return ({key(table, rows[j]): loc for loc, j in enumerate(order, 2)},
            {"rows": len(rows), "usd": f"{intended:.2f}"})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory; existing files are not overwritten")
    parser.add_argument("--seed", default="development-01")
    parser.add_argument("--rows", type=int, default=25000, help="Rows per table, 6 through 25,000")
    args = parser.parse_args()
    if not 6 <= args.rows <= 25000:
        parser.error("--rows must be in [6, 25000]")
    args.output.mkdir()
    old, new = special(False), special(True)
    controls = {side: {} for side in ("earlier", "current")}
    answers = []
    for side in controls:
        (args.output / side).mkdir()
    for table in HEAD:
        data = {"earlier": old[table], "current": new[table]}
        filler = []
        rng = random.Random(f"{args.seed}/{table}/large-cent-controls")
        for j in range(args.rows - 6):
            scope = [f"F{j % 193:03}", f"B{j % 7:02}"]
            ident = f"{j + 100000:07}"
            sku = 'Component, "' + chr(65 + j % 26) * (40 + j % 29) + '"'
            cents = rng.randrange(800_000_000_000_000, 950_000_000_000_000)
            detail = scope + [ident, "01", sku]
            filler.append({"claims": detail + [cents],
                           "responses": detail + [ident, "ISSUED", ident, cents, "routine"],
                           "postings": scope + [ident, ident, cents]}[table])
        locations = {}
        for side, rows in data.items():
            locations[side], controls[side][table] = write_table(
                args.output, table, side, rows + filler, args.seed)
        for i, action in enumerate(OPS[table]):
            a, b = key(table, old[table][i]), key(table, new[table][i])
            if action == "modified":
                assert a == b
                answers.append([table, action, list(a), locations["earlier"][a], locations["current"][b]])
            elif action == "rekey":
                assert a != b
                answers.extend([[table, "removed", list(a), locations["earlier"][a], None],
                                [table, "added", list(b), None, locations["current"][b]]])
    assert controls["earlier"] == controls["current"]
    assert len(answers) == 14
    for side, result in controls.items():
        (args.output / f"{side}-controls.json").write_text(json.dumps(result, indent=2) + "\n")
    (args.output / "answer-key.json").write_text(
        json.dumps({"columns": ["table", "operation", "scoped_key", "earlier_record", "current_record"],
                    "changes": sorted(answers)}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {6 * args.rows:,} records. Both snapshots have identical row counts and money totals.")


if __name__ == "__main__":
    main()
