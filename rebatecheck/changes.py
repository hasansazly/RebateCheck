"""Record-level comparison of two validated exports from the same period."""
import csv
from operator import itemgetter

from . import inputs
from .inputs import FIELDS, IDENTITY, ID_FIELDS, MONEY_FIELD


# Everything except the business key and the transient source record number.
COLUMNS = {t: tuple(f for f in cols if f not in ID_FIELDS[t]) for t, cols in FIELDS.items()}
PAYLOAD = {t: itemgetter(*("amount" if f == MONEY_FIELD[t] else f for f in fields))
           for t, fields in COLUMNS.items()}


def differences(reference, current):
    """Yield only changed rows. Validation has already established unique keys."""
    if reference.rows.keys() != FIELDS.keys() or current.rows.keys() != FIELDS.keys():
        raise ValueError("Compare two complete sets of claims, responses and postings")
    for table in FIELDS:
        key, payload = IDENTITY[table], PAYLOAD[table]
        left, right = reference.rows[table], current.rows[table]
        if inputs._native is not None and type(left) is list and type(right) is list:
            yield from inputs._native.table_differences(table, left, right, key, payload)
            continue
        remaining = {key(row): row for row in left}
        for row in right:
            identity = key(row)
            prior = remaining.pop(identity, None)
            if prior is None:
                yield table, "added", identity, None, row
            elif payload(prior) != payload(row):
                yield table, "modified", identity, prior, row
        for identity, prior in remaining.items():
            yield table, "removed", identity, prior, None


def changed_keys(reference, current):
    """Project the same comparison onto scoped operation keys, without rendering."""
    return {(t, action, *identity) for t, action, identity, _, _ in differences(reference, current)}


def changed_fields(table, prior, row):
    if prior is None or row is None:
        return list(FIELDS[table])
    values = PAYLOAD[table]
    return [field for field, left, right in zip(COLUMNS[table], values(prior), values(row))
            if left != right]


def changed_csv_keys(reference_raw, reference_mapping, current_raw, current_mapping,
                     *, reference_controls=None, controls=None):
    """Strict key-only preflight of two exports, with independent optional controls.

    Validates both inputs in reference/current order exactly like parse(), including
    UTF-8, schemas, SHA-256, duplicate IDs, row limits, money and statuses. Use
    inputs.parse and engine.reconcile for complete evidence and ordinary findings.
    The optional C backend omits only materialization of unrequested report rows.
    """
    if inputs._native is None:
        return changed_keys(inputs.parse(reference_raw, reference_mapping, controls=reference_controls),
                            inputs.parse(current_raw, current_mapping, controls=controls))
    known = {}
    # Only reuse exact built-in bytes, ordinary dictionaries and default
    # mappings. Equals after parsing is not sufficient to bypass a second parse.
    reuse_possible = (reference_mapping is None and current_mapping is None
                      and type(reference_raw) is dict and type(current_raw) is dict
                      and csv.field_size_limit() == 131072)
    post_spans = ()
    if (reference_controls is None and controls is None
            and type(reference_raw) is dict and type(current_raw) is dict):
        post_spans = tuple(t for t in FIELDS
                           if type(reference_raw.get(t)) is bytes
                           and type(current_raw.get(t)) is bytes
                           and len(current_raw[t]) >= 131072
                           and (not reuse_possible or reference_raw[t] != current_raw[t]))
    old = inputs._parse_indexes(reference_raw, reference_mapping, reference_controls,
                                known=known, post_spans=post_spans)
    # Stream changed bytes. For identical tables, verify current controls
    # independently against the already verified record index.
    result = set()
    reuse = {}
    if reuse_possible and csv.field_size_limit() == 131072:
        reuse = {t: old.hashes[t + ".csv"] for t in FIELDS
                 if type(reference_raw[t]) is bytes and type(current_raw.get(t)) is bytes
                 and reference_raw[t] == current_raw[t]}
    inputs._parse_indexes(current_raw, current_mapping, controls, prior=old.rows,
                          findings=result, known=known, reuse=reuse, post_spans=post_spans)
    return result
