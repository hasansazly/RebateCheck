"""Validated, local-only, in-memory CSV input."""
import csv
from dataclasses import dataclass
import hashlib
import io
import json
from pathlib import Path
from operator import itemgetter
import re

FIELDS = {
    "claims": "supplier branch claim line sku requested_usd".split(),
    "responses": "supplier branch claim line sku event status memo issued_usd reason".split(),
    "postings": "supplier branch memo posting posted_usd".split(),
}
MEMO_TABLES = ("responses", "postings")
MONEY_FIELD = {name: next(c for c in cols if c.endswith("_usd")) for name, cols in FIELDS.items()}
IDENTITY = {
    "claims": itemgetter("supplier","branch","claim","line"),
    "responses": itemgetter("supplier","branch","event"),
    "postings": itemgetter("supplier","branch","posting"),
}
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


def reader(raw, table):
    if not raw or len(raw)>MAX_FILE:
        raise ValueError(f"{table}.csv needs a header and must be at most 5 MiB")
    try:
        return csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),strict=True)
    except UnicodeError as exc:
        raise ValueError(f"{table}.csv must be UTF-8") from exc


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


def _record(table, columns, values, known):
    row = {}
    money = MONEY_FIELD[table]
    # Reuse already validated, nonempty strings only within this import.
    # Do not intern arbitrary identifiers in a process-wide cache.
    for field, value in zip(columns, values):
        if field == money:
            amount = cents(value)
            continue
        cached = known.get(value)
        if cached is not None:
            value = cached
        elif not value:
            if table != "responses" or field not in ("memo", "reason"):
                raise ValueError(f"Missing or invalid {field}")
        elif not clean(value):
            raise ValueError(f"Missing or invalid {field}")
        elif len(known) < 4096 and len(value) <= 128:
            known[value] = value
        row[field] = value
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


def check_controls(tables, controls):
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
        if spec["rows"] != len(rows):
            raise ValueError(f"{name}.csv row control expected {spec['rows']}, read {len(rows)}")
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


def _parse(raw, names, mapping, controls):
    if set(raw) != set(names):
        raise ValueError("Provide these input tables: " + ", ".join(names))
    if mapping is not None and (not isinstance(mapping, dict) or set(mapping) != set(names)):
        raise ValueError("Mapping must name exactly the selected input tables")
    tables, hashes, selected = {}, {}, {}
    known = {}
    for table in names:
        blob = raw[table]
        source = reader(blob, table)
        head = _header(source, table)
        columns = FIELDS[table]
        if mapping is None:
            if len(head) != len(columns):
                raise ValueError("Unexpected column count. Confirm extra columns with a mapping.")
            selected[table] = {name: name for name in columns}
        else:
            selected[table] = mapping[table]
        fields = positions(table, head, selected[table])
        ordered = list(fields.values()) == list(range(len(columns)))
        select = None if ordered else itemgetter(*fields.values())
        hashes[table + ".csv"] = hashlib.sha256(blob).hexdigest()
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
                row = _record(table, columns, select(values) if select else values, known)
                key = identify(row)
                if key in ids:
                    raise ValueError("repeated identifier within supplier and branch")
                ids.add(key)
                row["source"] = f"{table}.csv record {len(rows)+1}"
                rows.append(row)
        except (ValueError, csv.Error) as exc:
            raise ValueError(f"{table}.csv record {len(rows)+1} — {exc}") from exc
    if "claims" in tables and not tables["claims"]:
        raise ValueError("A batch must include at least one claim")
    return Batch(tables, hashes, selected, check_controls(tables, controls))
