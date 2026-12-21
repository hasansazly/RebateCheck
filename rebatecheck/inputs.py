"""Validated, local-only, in-memory CSV input."""
import csv
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
from operator import itemgetter
import re

try:
    from . import _native
except ImportError:
    _native = None  # Local source and compiler-free wheels remain supported.

FIELDS = {
    "claims": "supplier branch claim line sku requested_usd".split(),
    "responses": "supplier branch claim line sku event status memo issued_usd reason".split(),
    "postings": "supplier branch memo posting posted_usd".split(),
}
MEMO_TABLES = ("responses", "postings")
MONEY_FIELD = {name: next(c for c in cols if c.endswith("_usd")) for name, cols in FIELDS.items()}
ID_FIELDS = {
    "claims": ("supplier", "branch", "claim", "line"),
    "responses": ("supplier", "branch", "event"),
    "postings": ("supplier", "branch", "posting"),
}
IDENTITY = {table: itemgetter(*fields) for table, fields in ID_FIELDS.items()}
AMOUNT_INDEX = {t: [f for f in fields if f not in ID_FIELDS[t]].index(MONEY_FIELD[t])
                for t, fields in FIELDS.items()}
CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\ud800-\udfff]")
AMOUNT = re.compile(r"[0-9]{1,13}(?:[.][0-9]{1,2})?")
MAX_FILE = 5 * 1024 * 1024
MAX_ROWS = 25000
MAX_CONFIG = 65536


@dataclass
class Batch:
    rows: dict
    hashes: dict
    mapping: dict
    controls: dict | None = None


def read_files(folder, tables=FIELDS):
    raw = {}
    for table in tables:
        with (Path(folder) / (table + ".csv")).open("rb") as stream:
            raw[table] = stream.read(MAX_FILE+1)
    return raw


def config(raw):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("Repeated JSON key")
        return obj

    if not raw or len(raw)>MAX_CONFIG:
        raise ValueError("Expected a JSON configuration up to 64 KiB")
    try:
        obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ValueError("Cannot decode configuration JSON") from exc
    if not isinstance(obj,dict):
        raise ValueError("Expected a JSON object")
    return obj


def cents(value):
    if not AMOUNT.fullmatch(value):
        raise ValueError("Expected unsigned USD with up to two decimals")
    if len(value) >= 4 and value[-3] == ".":
        return int(value.replace(".", ""))
    dollars, _, part = value.partition(".")
    return int(dollars)*100 + int(part.ljust(2,"0"))


def clean(s):
    return len(s) <= 1024 and s.strip() == s and (s.isprintable() or not CONTROL.search(s))


def reader(raw, table, *, stream=False):
    """One reader construction per table; strict reference remains the default."""
    return _source(raw, table) if stream else _standard_reader(raw, table)


def _standard_reader(raw, table):
    if not raw or len(raw)>MAX_FILE:
        raise ValueError(f"{table}.csv needs a header and must be at most 5 MiB")
    try:
        return csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),strict=True)
    except UnicodeError as exc:
        raise ValueError(f"{table}.csv must be UTF-8") from exc


def _tail_reader(raw, start):
    return csv.reader(io.StringIO(raw[start:].decode("utf-8"), newline=""), strict=True)


def _source(raw, table):
    # Confirm complete UTF-8 before any header/row errors, as reader() does.
    # Non-default field limits, bytes-like subclasses and nonnative builds
    # use the standard implementation.
    if _native is None or type(raw) is not bytes or csv.field_size_limit() != 131072:
        return _standard_reader(raw, table)
    if not raw or len(raw)>MAX_FILE:
        raise ValueError(f"{table}.csv needs a header and must be at most 5 MiB")
    try:
        if not raw.isascii():
            raw.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError(f"{table}.csv must be UTF-8") from exc
    return _native.tokenize(raw, 131072, _tail_reader)


def _header(source, table):
    try:
        head = next(source, [])
    except csv.Error as exc:
        raise ValueError(f"{table}.csv contains an invalid header") from exc
    if not 1 <= len(head) <= 80 or any(not h or not clean(h) or len(h) > 128 for h in head):
        raise ValueError(f"{table}.csv requires 1–80 nonempty, clean column names")
    if len({h.casefold() for h in head}) != len(head):
        raise ValueError(f"{table}.csv has duplicate column names")
    return head


def headers(raw):
    if raw.keys() != FIELDS.keys():
        raise ValueError("Provide claims, responses and postings")
    return {name: _header(reader(blob, name), name) for name, blob in raw.items()}


def default_mapping(heads):
    return {name:{k:k if k in heads[name] else "" for k in columns}
            for name,columns in FIELDS.items() if name in heads}


def positions(table, head, mapping):
    if not isinstance(mapping,dict) or set(mapping)!=set(FIELDS[table]):
        raise ValueError(f"Provide all required {table} fields")
    for key, value in mapping.items():
        if not isinstance(value,str) or value not in head:
            raise ValueError(f"{table}.csv needs a source column for {key}")
    if len(set(mapping.values()))!=len(mapping):
        raise ValueError(f"Use each {table}.csv column at most once")
    return {key:head.index(mapping[key]) for key in FIELDS[table]}


def _uncached_text(value, field, known):
    if not value or not clean(value):
        raise ValueError(f"Missing or invalid {field}")
    if len(known) < 4096 and len(value) <= 128:
        known[value] = value
    return value


def _record(table, values, known):
    # The schema is fixed after mapping. Construct dictionaries in canonical
    # order, preserving validation/error order, and call the text validator
    # only on cache misses. Empty optional values never enter the text cache.
    get = known.get
    if table == "claims":
        supplier, branch, claim, line, sku, money = values
        row = {
            "supplier": get(supplier) or _uncached_text(supplier, "supplier", known),
            "branch": get(branch) or _uncached_text(branch, "branch", known),
            "claim": get(claim) or _uncached_text(claim, "claim", known),
            "line": get(line) or _uncached_text(line, "line", known),
            "sku": get(sku) or _uncached_text(sku, "sku", known),
            "amount": cents(money),
        }
    elif table == "postings":
        supplier, branch, memo, posting, money = values
        row = {
            "supplier": get(supplier) or _uncached_text(supplier, "supplier", known),
            "branch": get(branch) or _uncached_text(branch, "branch", known),
            "memo": get(memo) or _uncached_text(memo, "memo", known),
            "posting": get(posting) or _uncached_text(posting, "posting", known),
            "amount": cents(money),
        }
    else:
        supplier, branch, claim, line, sku, event, status, memo, money, reason = values
        row = {
            "supplier": get(supplier) or _uncached_text(supplier, "supplier", known),
            "branch": get(branch) or _uncached_text(branch, "branch", known),
            "claim": get(claim) or _uncached_text(claim, "claim", known),
            "line": get(line) or _uncached_text(line, "line", known),
            "sku": get(sku) or _uncached_text(sku, "sku", known),
            "event": get(event) or _uncached_text(event, "event", known),
            "status": get(status) or _uncached_text(status, "status", known),
            "memo": memo and (get(memo) or _uncached_text(memo, "memo", known)),
        }
        amount = cents(money)  # Preserve error priority before validating reason.
        row["reason"] = reason and (get(reason) or _uncached_text(reason, "reason", known))
        row["amount"] = amount
    if table=="responses":
        if row["status"]=="ISSUED":
            if not row["memo"] or row["amount"]<=0:
                raise ValueError("Issued credit needs a memo and positive amount")
        elif row["status"] in ("HOLD","REJECTED"):
            if row["memo"] or row["amount"] or not row["reason"]:
                raise ValueError("Held or rejected lines require a reason, no memo and zero issued")
        else:
            raise ValueError("Unsupported status, expected ISSUED, HOLD or REJECTED")
    elif row["amount"]<=0:
        raise ValueError("Use positive amounts")
    return row


def check_controls(tables, controls, *, compact=False, summarized=False):
    """Verify counts and amounts supplied independently of the CSV exports."""
    if controls is None:
        return None
    if not isinstance(controls, dict) or controls.keys() != tables.keys():
        raise ValueError("Supply independent controls for every input table")
    matched = {}
    for name, rows in tables.items():
        spec = controls[name]
        if (not isinstance(spec, dict) or spec.keys() != {"rows", "usd"}
                or type(spec["rows"]) is not int or not 0 <= spec["rows"] <= MAX_ROWS
                or not isinstance(spec["usd"], str)
                or not re.fullmatch(r"(?:0|[1-9][0-9]{0,17})[.][0-9]{2}", spec["usd"])):
            raise ValueError(f"{name}.csv controls require integer rows and exact USD such as 123.45")
        count = rows[0] if summarized else (sum(map(len, rows.values())) if compact else len(rows))
        if spec["rows"] != count:
            raise ValueError(f"{name}.csv row control expected {spec['rows']}, read {count}")
        if summarized:
            total = (rows[1]<<64)+rows[2]
        elif compact:
            # Compact payload is canonical non-identity fields, money included.
            payload = [field for field in FIELDS[name] if field not in ID_FIELDS[name]]
            amount_index = payload.index(MONEY_FIELD[name])
            total = sum(row[amount_index] for group in rows.values() for row in group.values())
        else:
            total = sum(row["amount"] for row in rows)
        if int(spec["usd"].replace(".", "")) != total:
            raise ValueError(f"{name}.csv amount control expected {spec['usd']}, "
                             f"read {total // 100}.{total % 100:02d}")
        matched[name] = dict(spec)
    return matched


def parse(raw, mapping=None, *, controls=None):
    return _parse(raw, FIELDS, mapping, controls)


def parse_memos(raw, mapping=None, *, controls=None):
    """Validate exactly the two exports used for memo reconciliation."""
    return _parse(raw, MEMO_TABLES, mapping, controls)


def _parse_indexes(raw, mapping, controls, *, prior=None, findings=None, known=None, reuse=None, post_spans=False):
    """Internal strictly validated compact representation for key-only preflight."""
    if _native is None:
        raise RuntimeError("Native accelerator is unavailable")
    return _parse(raw, FIELDS, mapping, controls, compact=True, prior=prior, findings=findings, known=known, reuse=reuse, post_spans=post_spans)


def _parse(raw, names, mapping, controls, *, compact=False, prior=None, findings=None, known=None, reuse=None, post_spans=False):
    if set(raw) != set(names):
        raise ValueError("Provide these input tables: " + ", ".join(names))
    if mapping is not None and (not isinstance(mapping, dict) or set(mapping) != set(names)):
        raise ValueError("Mapping must name exactly the selected input tables")
    tables, hashes, selected = {}, {}, {}
    summarized = prior is not None and controls is not None
    known = {} if known is None else known
    for table in names:
        if reuse and table in reuse:
            # The caller already checked exact byte equality and the default
            # mapping. Never reuse a reference *control*: check the current
            # controls in their original order using the validated amounts.
            index = prior.pop(table)
            count = sum(map(len, index.values()))
            if summarized:
                i = AMOUNT_INDEX[table]
                total = sum(row[i] for group in index.values() for row in group.values())
                tables[table] = (count, total >> 64, total & ((1 << 64)-1))
            else:
                tables[table] = count
            hashes[table + ".csv"] = reuse[table]
            selected[table] = {name: name for name in FIELDS[table]}
            del index
            continue
        blob = raw[table]
        source = reader(blob, table, stream=True)
        head = _header(source, table)
        columns = FIELDS[table]
        if mapping is None:
            if len(head) != len(columns):
                raise ValueError("Unexpected column count. Confirm extra columns with a mapping.")
            selected[table] = {name: name for name in columns}
        else:
            selected[table] = mapping[table]
        fields = positions(table, head, selected[table])
        ordered = len(head) == len(columns) and list(fields.values()) == list(range(len(columns)))
        select = None if ordered else itemgetter(*fields.values())
        hashes[table + ".csv"] = hashlib.sha256(blob).hexdigest()
        if _native is not None:
            columns_at = tuple(fields.values())
            if post_spans and table in post_spans:
                money_index = columns.index(MONEY_FIELD[table])
                if prior is None:
                    index = _native._posting_index(source, len(head), money_index, columns_at)
                    if index is not None:
                        tables[table] = (index, source, len(head), columns_at)
                        continue
                elif type(prior[table]) is tuple:
                    index, old_source, old_width, old_columns = prior[table]
                    trial = _native._posting_compare(source, len(head), money_index, columns_at, index)
                    del index
                    if trial is not None:
                        tables[table], posting_findings = trial
                        findings.update(posting_findings)
                        del prior[table]
                        continue
                    del prior[table]
                    prior[table] = _native.records(old_source, table, old_width,
                                                   old_columns, MAX_ROWS, csv.Error, True,
                                                   None, None, known, False)
            tables[table] = _native.records(source, table, len(head), columns_at,
                                             MAX_ROWS, csv.Error, compact,
                                             prior[table] if prior is not None else None, findings, known, summarized)
            if prior is not None:
                # The private reference index is consumed once each table has
                # been fully compared. No globally retained data.
                del prior[table]
            continue
        rows = tables[table] = []
        identify = IDENTITY[table]
        ids = set()
        try:
            for values in source:
                if not values:
                    continue
                if len(rows) >= MAX_ROWS:
                    raise ValueError("More than 25,000 records")
                if len(values) != len(head):
                    raise ValueError("Column count differs from header")
                row = _record(table, select(values) if select else values, known)
                key = identify(row)
                if key in ids:
                    raise ValueError("repeated identifier within supplier and branch")
                ids.add(key)
                row["source"] = f"{table}.csv record {len(rows)+1}"
                rows.append(row)
        except (ValueError, csv.Error) as exc:
            raise ValueError(f"{table}.csv record {len(rows)+1} — {exc}") from exc
    if "claims" in tables and not (tables["claims"][0] if summarized else tables["claims"]):
        raise ValueError("A batch must include at least one claim")
    return Batch(tables, hashes, selected, check_controls(tables, controls, compact=compact, summarized=summarized))
