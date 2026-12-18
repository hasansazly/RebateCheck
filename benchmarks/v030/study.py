"""No third-party imports. Replay complete reviews and verify the independent labels."""
from collections import Counter
import hashlib
import json
import sys

from benchmarks.v020.study import ROUNDS, compare
from rebatecheck import changes, engine, inputs
from . import challenge as c, seal
from .previous import engine as old_engine, inputs as old_inputs


def certificate(predictions):
    serial = [[i,sorted(predictions[i])] for i in sorted(predictions)]
    return hashlib.sha256(json.dumps(serial,separators=(",",":")).encode()).hexdigest()


def verify_pair(before, after, labels):
    if c.oracle(before, after) != labels:
        raise AssertionError("Independent oracle disagrees with planted answers")
    controls = c.controls(before)
    if controls != c.controls(after):
        raise AssertionError("Not a balanced challenge")
    for raw in (before, after):
        if old_engine.reconcile(old_inputs.parse(raw, controls=controls))["exceptions"]:
            raise AssertionError("Ordinary checks must balance")
    reference = inputs.parse(before, controls=controls)
    current = inputs.parse(after, controls=controls)
    report = engine.reconcile(current, reference=reference)
    alerts = report["exceptions"]
    found = {(item["table"],item["action"],*item["key"]) for item in alerts}
    if len(found) != len(alerts) or report["reference"]["changes"] != len(found):
        raise AssertionError("Duplicate or uncounted evidence")
    if found != changes.changed_keys(reference,current):
        raise AssertionError("Detail report and key projection disagree")
    if (report["result"] == "REVIEW") != bool(found):
        raise AssertionError("Misleading report status")
    return found, 2*sum(r["rows"] for r in controls.values())


def evaluate(seed, count=c.COUNT, profiles=c.PROFILES):
    expected, predicted = {}, {}
    actions = Counter()
    records = 0
    for i, (a,b,truth) in enumerate(c.cases(seed, count)):
        expected[i] = truth
        predicted[i], n = verify_pair(a,b,truth)
        records += n
        actions.update(key[1] for key in truth)
    clean = sum(not labels for labels in expected.values())
    limits = {}
    for name in profiles:
        a,b,truth = c.profile(seed,name)
        actual,n = verify_pair(a,b,truth)
        limits[name] = dict(records=n, items=len(truth), scores=c.score({0:truth},{0:actual}),
                            predictions_sha256=certificate({0:actual}), passed=actual == truth)
    return dict(seed=seed, batches=count, records=records, clean=clean, balanced_changed=count-clean,
                actions=dict(sorted(actions.items())), scores=c.score(expected,predicted),
                predictions_sha256=certificate(predicted), profiles=limits,
                passed=expected == predicted and all(m["passed"] for m in limits.values()))


def replay():
    seed = seal.locked_seed()
    seal.verify_list(c.HERE/"RESULTS.sha256")
    result = evaluate(seed)
    if result != json.loads((c.HERE/"results.json").read_bytes()):
        raise RuntimeError("Generated answers differ from the stored release")
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["--dev"]:
        print(json.dumps(evaluate(c.DEV,40),indent=2))
    elif sys.argv[1:] == ["--record"]:
        seal.create(c.HERE/"results.json", evaluate(seal.locked_seed()))
    else:
        raise SystemExit("Use python3 -m benchmarks.v030 to replay")
