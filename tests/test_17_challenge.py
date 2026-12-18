import hashlib
import unittest

from benchmarks.v030 import challenge as c
from benchmarks.v030.previous import engine, inputs


class Challenge(unittest.TestCase):
    def test_blind_spot(self):
        a, b, truth = c.pair("small", 8, ["posting_cent"])
        self.assertEqual(len(truth), 2)
        self.assertEqual({k[:2] for k in truth}, {("postings", "modified")})
        controls = c.controls(a)
        self.assertEqual(controls, c.controls(b))
        for raw in (a, b):
            self.assertFalse(engine.reconcile(inputs.parse(raw, controls=controls))["exceptions"])

    def test_all_modes_balance(self):
        for i, fault in enumerate(c.FAULTS):
            with self.subTest(fault=fault):
                a, b, answer = c.pair(str(i), 32, [fault] * 4)
                self.assertTrue(answer)
                self.assertEqual(c.oracle(a, b), answer)
                self.assertEqual(c.controls(a), c.controls(b))
                for raw in (a, b):
                    self.assertFalse(engine.reconcile(inputs.parse(raw))["exceptions"])

    def test_cosmetic(self):
        a, b, answer = c.pair("controls", 32, [])
        self.assertTrue(all(a[t] != b[t] for t in a))
        self.assertEqual(answer, c.oracle(a, b))
        self.assertFalse(answer)
        self.assertIn(b'"', b["responses"])

    def test_stable_and_independent(self):
        before = list(c.cases("abc", 25))
        self.assertEqual(before, list(c.cases("abc", 25)))
        self.assertNotEqual(before, list(c.cases("def", 25)))
        self.assertEqual(sum(not labels for _, _, labels in before), 5)
        for a, b, expected in before:
            self.assertEqual(c.oracle(a, b), expected)

    def test_ceiling(self):
        a, b, expected = c.profile("limit", "needle")
        self.assertEqual(len(expected), 2)
        self.assertEqual(c.controls(a), c.controls(b))
        for spec in c.controls(a).values():
            self.assertEqual(spec["rows"], 25000)
            self.assertGreater(int(spec["usd"].replace(".", "")), 2**63)
        self.assertEqual(c.oracle(a,b), expected)
        for raw in (a,b):
            self.assertTrue(all(len(x) <= 5*1024*1024 for x in raw.values()))
            self.assertFalse(engine.reconcile(inputs.parse(raw))["exceptions"])

    def test_score_scope(self):
        e = {0: {("claims","modified","A","B","C","01")}, 1: set()}
        p = {0: {("claims","added","A","B","C","01")}, 1:set()}
        self.assertEqual(c.score(e,p)["f1"], 0)
        with self.assertRaises(ValueError):
            c.score(e,{0:p[0]})
        with self.assertRaises(ValueError):
            c.score(e,{0:[],1:set()})

    def test_protocol(self):
        for line in (c.HERE / "protocol.sha256").read_text().splitlines():
            h, path = line.split("  ")
            self.assertEqual(hashlib.sha256((c.ROOT/path).read_bytes()).hexdigest(),h)
