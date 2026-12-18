"""Generator, planted labels and independent Decimal cross-check. No application imports."""
import csv
from decimal import Decimal
import io
from pathlib import Path
import random
from benchmarks.protocol import HEAD, money, score  # original, frozen scoring rule

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEV = "balanced-exports-dev-03"
COUNT = 1000
PROFILES = {"tiny": 8, "small": 256, "medium": 4096, "dense": 25000, "needle": 25000}
FAULTS = ("posting_cent", "line_cent", "event_memo", "posting_memo", "product", "event_id",
          "posting_id", "claim_line", "supplier", "claim_id", "event_line", "unicode")
KEYS = {"claims": (0,1,2,3), "responses": (0,1,5), "postings": (0,1,3)}
AMOUNT = {"claims": 5, "responses": 8, "postings": 4}


def controls(raw):
    result = {}
    for name, blob in raw.items():
        rows = list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))
        col = HEAD[name].split()[AMOUNT[name]]
        total = sum(Decimal(r[col]) for r in rows)
        result[name] = {"rows": len(rows), "usd": format(total, ".2f")}
    return result


def indexed(raw):
    out = {}
    for table, blob in raw.items():
        cols = HEAD[table].split()
        for r in csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))):
            amount = cols[AMOUNT[table]]
            r[amount] = Decimal(r[amount])
            k = (table, *(r[cols[i]] for i in KEYS[table]))
            if k in out:
                raise ValueError("Duplicate generated identity")
            out[k] = r
    return out


def oracle(before, after):
    left, right = indexed(before), indexed(after)
    result = set()
    for k in left.keys() | right.keys():
        if left.get(k) != right.get(k):
            action = "added" if k not in left else "removed" if k not in right else "modified"
            result.add((k[0], action, *k[1:]))
    return result


def block(index, rng, needle):
    scope = [("A|B","C"), ("A","B|C"), ("A","C"), ('A, "Ω"', "C")][index % 4]
    prefix = f"{index//4:05d}"
    if needle:
        scope, prefix = ("Σ", "01"), str(index)
    rows = {k: [] for k in HEAD}
    amounts = [rng.randrange(500_000_000_000_000, 900_000_000_000_000) if needle
               else rng.randrange(500, 500000) for _ in range(8)]
    amounts[3] = amounts[2]
    if not needle:
        amounts[5] = 100 * rng.randrange(10, 500)
    for j, n in enumerate(amounts):
        line = f"{j:02d}"
        claim = [*scope, "C." + prefix, line]
        sku = ['A,"B"', "0001", "NA", "NA", "Café", "NULL", "W", "W"][j]
        memo = "SHARED" if needle else prefix + "." + ("00" if j == 1 else line)
        if j == 7 and not needle and index % 2:
            # Two replies for the last claim, paid on two separate memos.
            claim[-1] = "06"
            rows["claims"][-1][-1] += n
        else:
            rows["claims"].append(claim + [sku, n])
        rows["responses"].append(claim + [sku, f"E{prefix}.{line}", "ISSUED", memo, n, ""])
        rows["postings"].append([*scope, memo, f"P{prefix}.{line}", n])
    return rows


def plant(rows, fault, index, truth):
    """List the expected operations as we edit the generating records."""
    def label(t, j, action):
        row = rows[t][j]
        truth.add((t, action, *(row[k] for k in KEYS[t])))

    def edit(t, j, col, value):
        key_change = col in KEYS[t]
        label(t, j, "removed" if key_change else "modified")
        rows[t][j][col] = value
        if key_change:
            label(t, j, "added")

    if fault in ("posting_cent", "line_cent"):
        for t in (("postings",) if fault == "posting_cent" else ("claims", "responses")):
            k = AMOUNT[t]
            for j, diff in ((0, 1), (1, -1)):
                edit(t, j, k, rows[t][j][k]+diff)
    elif fault in ("event_memo", "posting_memo", "event_line"):
        t, col = {"event_memo": ("responses", 7), "posting_memo": ("postings", 2),
                  "event_line": ("responses", 3)}[fault]
        x, y = rows[t][2][col], rows[t][3][col]
        edit(t, 2, col, y)
        edit(t, 3, col, x)
    elif fault in ("product", "unicode", "claim_line", "claim_id"):
        col, value = {"product": (4, "Cafe"), "unicode": (4, "Cafe\u0301"),
                      "claim_line": (3, "4"), "claim_id": (2, "NEW" + str(index))}[fault]
        for t in ("claims", "responses"):
            edit(t, 4, col, value)
    elif fault == "supplier":
        for t in HEAD:
            edit(t, 5, 0, f"Replacement {index}")
    elif fault in ("event_id", "posting_id"):
        t, k = ("responses", 5) if fault == "event_id" else ("postings", 3)
        edit(t, 4, k, f"R.{index}")
    else:
        raise ValueError("Unknown fault")


def render(data, rng, other):
    raw = {}
    for t, rows in data.items():
        stream = io.StringIO(newline="")
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL if other else csv.QUOTE_MINIMAL,
                            lineterminator="\n" if other else "\r\n")
        head = HEAD[t].split()
        order = list(range(len(head)))
        if other:
            rng.shuffle(order)
        writer.writerow([head[k] for k in order])
        rng.shuffle(rows)
        for row in rows:
            k = AMOUNT[t]
            amount = money(row[k])
            if other:
                amount = amount.rstrip("0").rstrip(".")
            writer.writerow([row[j] if j != k else amount for j in order])
        raw[t] = stream.getvalue().encode("utf-8-sig" if other else "utf-8")
    return raw


def pair(seed, size, faults, *, needle=False):
    if size % 8 or size <= 0 or len(faults) > size//8:
        raise ValueError("Expected complete groups of eight")
    rng = random.Random(seed)
    which = dict(zip(rng.sample(range(size//8), len(faults)), faults))
    before, after = ({k: [] for k in HEAD} for _ in range(2))
    truth = set()
    for i in range(size//8):
        rows = block(i, rng, needle)
        for t, group in rows.items():
            before[t].extend(r.copy() for r in group)
        if i in which:
            plant(rows, which[i], i, truth)
        for t, group in rows.items():
            after[t].extend(group)
    return render(before, rng, False), render(after, rng, True), truth


def cases(seed, count):
    rng = random.Random("cases/" + seed)
    for i in range(count):
        faults = []
        if i % 5:
            faults = [FAULTS[(i - i // 5 - 1) % len(FAULTS)]]
            faults.extend(rng.sample(FAULTS, rng.randrange(4)))
        yield pair(f"{seed}/case/{i}", 32, faults)


def profile(seed, name):
    size = PROFILES[name]
    if name == "needle":
        return pair(seed+"/needle", size, ["posting_cent"], needle=True)
    count = size//8 if name == "dense" else max(1, size//64)
    rng = random.Random(seed+"/timing/"+name)
    return pair(seed+"/"+name, size, [rng.choice(FAULTS) for _ in range(count)])
