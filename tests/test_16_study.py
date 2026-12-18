import hashlib
import json
import statistics
import unittest

from benchmarks import protocol
from benchmarks.v020 import study
from benchmarks.v030 import legacy


class ReleaseStudy(unittest.TestCase):
    def test_predeclared_protocol(self):
        study.check_protocol()
        self.assertEqual(study.digest(study.ROOT / "docs/STUDY_020.md"),
                         "8325d21bdc3d30646eebfaad4c2ba10c3579fafaacbe119b1378f3172860ac9c")
        self.assertEqual(study.SIZES, (16, 256, 2048, 8192))

    def test_thresholds_and_paired_counts(self):
        other = [100] * 15
        for candidate, status in (([90]*12+[110]*3, "faster"),
                                  ([75]*11+[101]*4, "inconclusive"),
                                  ([91]*15, "inconclusive"), ([100]*15, "inconclusive"),
                                  ([120]*15, "slower")):
            self.assertEqual(study.compare(candidate, other)["outcome"], status)
        for bad in ([], [100]*14, [0]*15, [-1]*15, [False]*15):
            with self.assertRaises(ValueError):
                study.compare(bad, other)

    def test_control_challenges(self):
        first, truth = next(protocol.cases("controls-dev", 1))
        self.assertFalse(truth)
        before = json.dumps(first)
        self.assertEqual(study.challenge(first), {"accepted": 1, "omission": 1, "substitution": 1})
        self.assertEqual(json.dumps(first), before)

    def test_development(self):
        self.assertEqual(study.evaluate("development-only", 10)["identical_reports"], 10)

    def test_replay(self):
        result = legacy.replay()
        self.assertEqual(result["batches"], 600)
        self.assertEqual(result["clean"], 120)
        self.assertEqual(result["identical_reports"], 600)
        self.assertEqual(result["controls"], {"accepted":120,"omission":120,"substitution":120})
        self.assertEqual(result["scores"]["candidate"]["fp"], 0)
        self.assertEqual(result["scores"]["candidate"]["fn"], 0)
        self.assertTrue(result["passed"])

    def test_stored_comparison(self):
        self.assertEqual(study.ROUNDS, 15)
        seed = legacy.replay()['seed']
        times = json.loads((study.HERE / "timings.json").read_bytes())
        result = json.loads((study.HERE / "results.json").read_bytes())
        self.assertEqual(times["seed"], seed)
        self.assertEqual(times["batches"], 600)
        for group in ("csv", "validated"):
            self.assertEqual(set(times["accuracy"][group]), set(study.METHODS))
            for score in times["accuracy"][group].values():
                self.assertEqual(score, result["phases"]["memo"]["candidate"])
        self.assertEqual(list(times["sizes"]), list(map(str, study.SIZES)))
        for row in times["sizes"].values():
            for name in ("full","csv","validated"):
                panel = row[name]
                methods = ("rebatecheck","previous") if name == "full" else study.METHODS
                self.assertEqual(set(panel["samples_ns"]), set(methods))
                self.assertEqual(set(panel["comparisons"]), set(methods)-{"rebatecheck"})
                for method, samples in panel["samples_ns"].items():
                    self.assertEqual(len(samples), 15)
                    self.assertEqual(statistics.median(samples), panel["median_ns"][method])
                    if method != "rebatecheck":
                        self.assertEqual(study.compare(panel["samples_ns"]["rebatecheck"], samples),
                                         panel["comparisons"][method])
        for line in (study.HERE / "RESULTS.sha256").read_text().splitlines():
            sha, name = line.split("  ")
            self.assertEqual(hashlib.sha256((study.ROOT / name).read_bytes()).hexdigest(), sha)

    def test_cannot_redraw(self):
        from benchmarks.v020 import seal
        with self.assertRaisesRegex(RuntimeError, "Never redraw"):
            seal.draw("deliberately incorrect")
        with self.assertRaisesRegex(RuntimeError, "already locked"):
            seal.lock()
