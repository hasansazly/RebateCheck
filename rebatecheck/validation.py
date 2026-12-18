"""Compare an import with independently supplied expectations, locally."""
from collections import Counter

from . import accounting
from .engine import reconcile

FIELDS = ("stage", "key", "flags", "left_usd", "right_usd",
          "left_minus_right_usd", "source_records")


def signature(item):
    if not isinstance(item, dict) or set(item) != set(FIELDS):
        raise ValueError("Unexpected finding fields")
    values = []
    for field in FIELDS:
        value = item[field]
        if field in ("key", "flags", "source_records"):
            if (not isinstance(value, list) or not value
                    or not all(isinstance(s, str) and s for s in value)):
                raise ValueError("Invalid finding list")
            value = tuple(value) if field == "key" else tuple(sorted(value))
        elif not isinstance(value, str) or not value:
            raise ValueError("Expected nonempty finding text")
        values.append(value)
    return tuple(values)


def verify(folder, mapping, controls, expected):
    if (controls is None or not isinstance(expected, dict) or set(expected) != {"findings"}
            or not isinstance(expected["findings"], list)):
        raise ValueError("Provide controls and a list of findings")
    truth = Counter(signature(item) for item in expected["findings"])
    batch = accounting.load(accounting.read_files(folder), mapping, controls=controls)
    observed = Counter(signature({k: f[k] for k in FIELDS})
                       for f in reconcile(batch)["exceptions"])
    return {"result": "MATCH" if truth == observed else "MISMATCH",
            "expected": truth.total(), "actual": observed.total(),
            "missing": (truth-observed).total(), "unexpected": (observed-truth).total()}
