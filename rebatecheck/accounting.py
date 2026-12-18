"""Explicit, local accounting imports. Keep the strict CSV entry point unchanged."""
import csv
import hashlib
import io
from pathlib import Path
import re

from . import inputs, workbook

ALIASES = {
    "supplier": ("supplier id", "supplier code", "vendor", "vendor id", "vendor code", "vendor no"),
    "branch": ("branch id", "branch code", "branch no"),
    "claim": ("claim id", "claim no", "claim number", "claim reference"),
    "line": ("claim line", "line id", "line no", "line number", "claim line id"),
    "sku": ("item code", "item sku", "product code", "item number"),
    "event": ("event id", "event no", "credit event id", "response id"),
    "status": ("credit status", "response status"),
    "memo": ("memo id", "credit memo", "credit memo no", "credit memo number", "memo no"),
    "posting": ("posting id", "posting no", "ledger entry id", "posting reference"),
    "reason": ("reason code", "credit reason", "response reason", "reason text"),
    "requested_usd": ("requested amount", "claim amount", "requested amount usd"),
    "issued_usd": ("issued amount", "credit amount", "issued amount usd"),
    "posted_usd": ("posted amount", "posted amount usd", "ledger amount"),
}
USD = re.compile(r"\$?(?:[0-9]{1,13}(?:\.[0-9]{1,2})?|[1-9][0-9]{0,2}(?:,[0-9]{3})+\.[0-9]{2})")
CURRENCY = {"currency", "currency code", "transaction currency", "amount currency", "currency id",
            "documentcurrency", "document currency", "txn currency cd", "currencyref value"}
CREDIT_TYPES = {"vendor credit", "bill credit", "supplier credit", "vendorcredit",
                "supplier credit memo", "vendor credit memo", "credit memo"}


def check_posting(cells, kinds, indicators):
    if (any(label(cells[i]) not in CREDIT_TYPES for i in kinds)
            or any(cells[i].casefold() not in {"x", "true", "1"} for i in indicators)):
        raise ValueError("Provide a credit-only extract and verify each transaction type")


def label(text):
    return re.sub(r"[ _#.\-]+", " ", text.casefold()).strip()


def suggest(heads):
    result = {}
    for table, columns in inputs.FIELDS.items():
        result[table] = {}
        for key in columns:
            names = (label(key), *ALIASES[key])
            candidates = [h for h in heads[table] if label(h) in names]
            if (key == "posting" and any(label(h) == "transaction type" for h in heads[table])):
                # A vendor report can use Posting for a yes/no flag.
                candidates = [h for h in candidates if label(h) != "posting"]
            result[table][key] = candidates[0] if len(candidates) == 1 else ""
    return result


def read_files(folder):
    result = {}
    for table in inputs.FIELDS:
        paths = [p for p in Path(folder).iterdir() if p.stem.casefold() == table
                 and p.suffix.lower() in (".csv", ".tsv", ".xlsx")]
        if len(paths) != 1 or not paths[0].is_file():
            raise ValueError(f"Supply just one {table} file (.csv, .tsv or .xlsx)")
        with paths[0].open("rb") as stream:
            blob = stream.read(inputs.MAX_FILE + 1)
        if paths[0].suffix.lower() != "."+kind(blob)[0]:
            raise ValueError(f"{table} file extension differs from content")
        result[table] = blob
    return result


def kind(blob):
    if not 0 < len(blob) <= inputs.MAX_FILE:
        raise ValueError("Expected a nonempty file up to 5 MiB")
    if blob.startswith(b"PK\x03\x04"):
        return "xlsx", None
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("Choose a UTF-8 delimited file or a single-sheet XLSX") from exc
    header = text.split("\n", 1)[0].split("\r", 1)[0]
    # Punctuation inside a quoted field is data. Treat mixed separators
    # outside quotes as ambiguous even when one appears more often.
    matches = []
    quoted = False
    for char in header:
        if char == '"':
            quoted = not quoted
        elif not quoted and char in ",;\t" and char not in matches:
            matches.append(char)
    if quoted:
        raise ValueError("Malformed quoted header")
    if len(matches) != 1:
        raise ValueError("Expected one clear delimiter in the first row")
    return ("tsv" if matches[0] == "\t" else "csv"), matches[0]


def rows(blob, delimiter):
    if delimiter is None:
        yield from workbook.rows(blob)
        return
    source = csv.reader(io.StringIO(blob.decode("utf-8-sig"), newline=""),
                        delimiter=delimiter, strict=True)
    try:
        while True:
            number = source.line_num + 1
            cells = next(source, None)
            if cells is None:
                break
            if cells:
                yield number, cells
    except csv.Error as exc:
        raise ValueError(f"Malformed delimited record at row {number}") from exc


def open_table(blob, table):
    extension, delimiter = kind(blob)
    source = rows(blob, delimiter)
    head = inputs._header((row for _, row in source), table)
    return table+"."+extension, head, source


def headers(raw):
    if raw.keys() != inputs.FIELDS.keys():
        raise ValueError("Provide claims, responses and postings")
    return {table: open_table(raw[table], table)[1] for table in inputs.FIELDS}


def convert(cells, fields, currencies):
    if any(cells[i] != "USD" for i in currencies):
        raise ValueError("Every currency must be USD")
    result = []
    for field, i in fields.items():
        value = cells[i]
        if field.endswith("_usd"):
            if isinstance(value, workbook.OtherNumber):
                raise ValueError("Use a plain numeric USD amount")
            if isinstance(value, workbook.Number) and not inputs.AMOUNT.fullmatch(value):
                raise ValueError("Use a stored numeric USD value with at most two decimals")
            if not USD.fullmatch(value):
                raise ValueError("Expected unsigned US dollars, e.g. 1200.00 or $1,200.00")
            value = value.removeprefix("$").replace(",", "")
            inputs.cents(value)
        elif type(value) is not str:
            raise ValueError(f"Export {field} as text to preserve identifiers")
        elif field == "posting" and value.casefold() in {"yes", "no", "true", "false"}:
            raise ValueError("Use a stable posting ID instead of a yes/no flag")
        elif field == "status" and value.isascii():
            value = value.upper()
        result.append(value)
    return result


def load(raw, mapping, *, controls=None):
    if (not isinstance(mapping, dict) or mapping.keys() != inputs.FIELDS.keys()
            or raw.keys() != inputs.FIELDS.keys()):
        raise ValueError("Confirm a mapping for all three accounting exports")
    normalized, hashes, locations = {}, {}, {}
    for table in inputs.FIELDS:
        name, head, source = open_table(raw[table], table)
        fields = inputs.positions(table, head, mapping[table])
        currencies = [i for i, h in enumerate(head) if label(h) in CURRENCY]
        kinds = [i for i, h in enumerate(head) if label(h) == "transaction type"] if table == "postings" else []
        indicators = [i for i, h in enumerate(head) if label(h) in
                      ("supplierinvoiceiscreditmemo", "supplier invoice is credit memo")] if table == "postings" else []
        if set(fields.values()).intersection(kinds + indicators):
            raise ValueError("Keep credit indicators separate from business fields")
        if set(fields.values()).intersection(currencies):
            raise ValueError("Currency cannot be mapped as a business field")
        hashes[name] = hashlib.sha256(raw[table]).hexdigest()
        locations[table] = []
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(inputs.FIELDS[table])
        for number, cells in source:
            if len(cells) != len(head) or len(locations[table]) >= inputs.MAX_ROWS:
                raise ValueError(f"{name} row {number} — check column count and row limit")
            try:
                if kinds or indicators:
                    check_posting(cells, kinds, indicators)
                writer.writerow(convert(cells, fields, currencies))
            except ValueError as exc:
                raise ValueError(f"{name} row {number} — {exc}") from exc
            locations[table].append(f"{name} row {number}")
        normalized[table] = stream.getvalue().encode("utf-8")
    try:
        batch = inputs.parse(normalized, controls=controls)
    except ValueError as exc:
        match = re.match(r"(claims|responses|postings)\.csv record ([0-9]+) — (.*)", str(exc))
        if match and 1 <= int(match[2]) <= len(locations[match[1]]):
            raise ValueError(locations[match[1]][int(match[2])-1]+" — "+match[3]) from exc
        raise
    for table, records in batch.rows.items():
        for record, location in zip(records, locations[table], strict=True):
            record["source"] = location
    return inputs.Batch(batch.rows, hashes, mapping, batch.controls)


def prioritize(report):
    """Stable presentation order only. Never sum overlapping stages."""
    def magnitude(item):
        return abs(int(item["left_minus_right_usd"].replace(".", "")))
    report["exceptions"].sort(key=magnitude, reverse=True)
    return report
