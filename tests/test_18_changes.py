import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmarks.v030 import challenge as c
from benchmarks.protocol import raw_files
from rebatecheck import engine, inputs
from tests.test_03_inputs import base, sample


def compare(a, b, **kwargs):
    return engine.reconcile(inputs.parse(b), reference=inputs.parse(a), **kwargs)


def changed(result):
    return {(r["table"], r["action"], *r["key"]) for r in result["exceptions"]
            if r["stage"] == "reference_vs_current"}


class Changes(unittest.TestCase):
    def test_cent_source_and_amounts(self):
        d = base()
        d["postings"] = [["S","A","M","P","1.50"], ["S","A","M","Q","0.50"]]
        a = raw_files(d)
        d["postings"][0][4] = "1.49"
        d["postings"][1][4] = "0.51"
        d["postings"].reverse()
        b = raw_files(d)
        self.assertFalse(engine.reconcile(inputs.parse(b))["exceptions"])
        report = compare(a,b)
        self.assertEqual(report["result"], "REVIEW")
        self.assertEqual(report["reference"]["changes"], 2)
        first, second = report["exceptions"]
        self.assertEqual(first["key"], ["S","A","P"])
        self.assertEqual(first["changed_fields"], ["posted_usd"])
        self.assertEqual(first["source_records"], ["Reference postings.csv record 1",
                                                   "Current postings.csv record 2"])
        self.assertEqual([x["usd"] for x in first["details"]], ["1.50","1.49"])
        self.assertEqual([x["left_minus_right_usd"] for x in (first,second)], ["0.01","-0.01"])
        self.assertEqual(report["reference"]["input_sha256"], inputs.parse(a).hashes)
        self.assertEqual(report["input_sha256"], inputs.parse(b).hashes)

    def test_development(self):
        from rebatecheck.changes import changed_keys
        for a,b,expected in c.cases(c.DEV, 100):
            result = compare(a,b)
            self.assertEqual(changed(result), expected)
            self.assertEqual(changed_keys(inputs.parse(a),inputs.parse(b)), expected)
            self.assertEqual(len(result["exceptions"]),len(expected))
            self.assertEqual(result["result"], "REVIEW" if expected else "NO_DIFFERENCE_FOUND")

    def test_exact_differences(self):
        old = base()
        new = copy.deepcopy(old)
        new["responses"][0][6:] = ["HOLD", "", "0", "investigate"]
        old_batch = inputs.parse(raw_files(old))
        new_batch = inputs.parse(raw_files(new))
        snapshot = copy.deepcopy((old_batch, new_batch))
        report = engine.reconcile(new_batch, reference=old_batch)
        self.assertEqual((old_batch, new_batch), snapshot)
        self.assertEqual(len(report["exceptions"]),3)
        delta = report["exceptions"][-1]
        self.assertEqual(delta["changed_fields"], ["status","memo","issued_usd","reason"])
        self.assertEqual(delta["key"], ["S","A","E"])

    def test_ordinary_review_cannot_disappear(self):
        normal = engine.reconcile(inputs.parse(sample()))
        report = compare(sample(),sample())
        self.assertEqual(report["exceptions"], normal["exceptions"])
        self.assertEqual(report["reference"]["changes"], 0)
        self.assertEqual(report["result"], "REVIEW")
        extra = base()
        extra["responses"][0][-1] = "approved"
        result = compare(raw_files(base()),raw_files(extra),policy={"S":["approved"]})
        self.assertEqual(result["approved_note_events"],1)
        self.assertEqual(result["exceptions"][0]["changed_fields"],["reason"])

    def test_add_remove_and_empty_inputs(self):
        a = base()
        a["responses"] = a["postings"] = []
        a, b = raw_files(a), raw_files(base())
        for x,y,kind in ((a,b,"added"),(b,a,"removed")):
            report = compare(x,y)
            self.assertEqual(changed(report), {("responses",kind,"S","A","E"),
                                               ("postings",kind,"S","A","P")})
            for row in report["exceptions"][-2:]:
                self.assertEqual(len(row["source_records"]),1)
                self.assertEqual(row["action"],kind)
        with self.assertRaises(ValueError):
            engine.reconcile(inputs.parse(b),reference=inputs.parse_memos(
                {k:b[k] for k in inputs.MEMO_TABLES}))

    def test_order_and_case(self):
        for kind in c.FAULTS:
            a,b,expected = c.pair("permutation", 32, [kind]*4)
            report = compare(a,b)
            self.assertEqual(changed(report), expected)
            ids = [(r["table"],r["key"]) for r in report["exceptions"]]
            self.assertEqual(ids, sorted(ids))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ref = root/"earlier"
            ref.mkdir()
            def run(*args):
                return subprocess.run([sys.executable,"-m","rebatecheck","check",root,*args],
                                      capture_output=True,timeout=12)
            a,b,_ = c.pair("cli", 8, ["line_cent"])
            for path,raw in ((ref,a),(root,b)):
                for k,blob in raw.items():
                    (path/(k+".csv")).write_bytes(blob)
            self.assertEqual(run().returncode,0)
            result = run("--against",ref)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["exceptions"]),4)
            self.assertEqual(inputs.read_files(ref),a)
            self.assertEqual(inputs.read_files(root),b)
            earlier = ref/"claims.csv"
            earlier.write_bytes(a["claims"].replace(b"claim,",b"ClaimID,"))
            mapping = inputs.default_mapping(inputs.headers(a))
            mapping["claims"]["claim"]="ClaimID"
            m = root/"ref.json"
            m.write_text(json.dumps(mapping))
            mapped = run("--against",ref,"--against-mapping",m)
            self.assertEqual(mapped.returncode,1,mapped.stderr)
            self.assertEqual(json.loads(mapped.stdout)["reference"]["mapping"],mapping)
            earlier.unlink()
            for flags in (("--against",ref),("--against-mapping",m),("--against",root)):
                p=run(*flags)
                self.assertEqual((p.returncode,p.stdout),(2,b""))
                self.assertEqual(json.loads(p.stderr)["result"],"INVALID_BATCH")
