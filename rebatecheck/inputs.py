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
    dollars, _, part = value.partition(".")
    return int(dollars)*100 + int(part.ljust(2,"0"))


def clean(s):
    return (len(s)<=1024 and s.strip()==s and
            not CONTROL.search(s))


def reader(raw, table):
    if not raw or len(raw)>MAX_FILE:
        raise ValueError(f"{table}.csv needs a header and must be at most 5 MiB")
    try:
        return csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""),strict=True)
    except UnicodeError as exc:
        raise ValueError(f"{table}.csv must be UTF-8") from exc


def headers(raw, tables=FIELDS):
    if set(raw) != set(tables):
        raise ValueError("Provide these input tables: " + ", ".join(tables))
    result = {}
    for table, blob in raw.items():
        try:
            head = next(reader(blob,table),[])
        except csv.Error as exc:
            raise ValueError(f"{table}.csv contains an invalid header") from exc
        if not 1<=len(head)<=80 or any(not h or not clean(h) or len(h)>128 for h in head):
            raise ValueError(f"{table}.csv requires 1–80 nonempty, clean column names")
        if len({h.casefold() for h in head})!=len(head):
            raise ValueError(f"{table}.csv has duplicate column names")
        result[table] = head
    return result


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


def validate(table,row):
    for field,value in row.items():
        optional = table=="responses" and field in ("memo","reason")
        if not clean(value) or (not optional and not value):
            raise ValueError(f"Missing or invalid {field}")
    money = MONEY_FIELD[table]
    row["amount"] = cents(row.pop(money))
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
    heads = headers(raw, names)
    if mapping is None:
        mapping=default_mapping(heads)
        if any(len(heads[k])!=len(FIELDS[k]) for k in names):
            raise ValueError("Unexpected column count. Confirm extra columns with a mapping.")
    if not isinstance(mapping,dict) or set(mapping)!=set(names):
        raise ValueError("Mapping must name exactly the selected input tables")
    tables,hashes={},{}
    for table,head in heads.items():
        fields=positions(table,head,mapping[table])
        hashes[table+".csv"]=hashlib.sha256(raw[table]).hexdigest()
        rows=tables[table]=[]
        ids=set()
        source=reader(raw[table],table)
        next(source)
        try:
            for values in source:
                if not values:
                    continue
                if len(rows)>=MAX_ROWS:
                    raise ValueError("More than 25,000 records")
                if len(values)!=len(head):
                    raise ValueError("Column count differs from header")
                row={name:values[idx] for name,idx in fields.items()}
                validate(table,row)
                key=IDENTITY[table](row)
                if key in ids:
                    raise ValueError("repeated identifier within supplier and branch")
                ids.add(key)
                row["source"]=f"{table}.csv record {len(rows)+1}"
                rows.append(row)
        except (ValueError,csv.Error) as exc:
            raise ValueError(f"{table}.csv record {len(rows)+1} — {exc}") from exc
    if "claims" in tables and not tables["claims"]:
        raise ValueError("A batch must include at least one claim")
    return Batch(tables, hashes, mapping, check_controls(tables, controls))
