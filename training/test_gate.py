"""Executable RebateCheck training gates, with planted expectations."""
import csv
from copy import deepcopy
from decimal import Decimal
import io
from html import unescape
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from rebatecheck import inputs, changes, engine, accounting, reports
from .balanced_fixture import HEAD

ROOT = Path(__file__).resolve().parents[1]


def claim(s="A", b="N", c="0007", amount="10.00", sku='Valve, "blue"'):
    return [s, b, c, "01", sku, amount]


def keys(*values):
    return set(values)


def encode(table, rows, *, recode=False, headings=None):
    header = headings or HEAD[table]
    stream = io.StringIO(newline="")
    order = range(len(header) - 1, -1, -1) if recode else range(len(header))
    w = csv.writer(stream, quoting=csv.QUOTE_ALL if recode else csv.QUOTE_MINIMAL,
                   lineterminator="\r\n" if recode else "\n")
    w.writerow([header[i] for i in order])
    for row in rows:
        w.writerow([row[i] for i in order])
    return stream.getvalue().encode("utf-8-sig" if recode else "utf-8")


def files(c=(), r=(), p=(), *, recode=False):
    return {t: encode(t, rows, recode=recode)
            for t, rows in zip(HEAD, (c, r, p), strict=True)}


def findings(a,b,**kwargs):
    return changes.changed_csv_keys(a,None,b,None,**kwargs)


def response(event, amount, memo="M-7", *, claim_id="0007", status="ISSUED", reason=""):
    return ["A","N",claim_id,"01","SKU",event,status,memo,amount,reason]


def controls(raw):
    result = {}
    for table, blob in raw.items():
        rows = list(csv.DictReader(io.StringIO(blob.decode("utf-8-sig"))))
        money = next(x for x in HEAD[table] if x.endswith("_usd"))
        result[table] = {"rows": len(rows), "usd": f"{sum(Decimal(r[money]) for r in rows):.2f}"}
    return result


class Gates(unittest.TestCase):
    def test_01_balanced_full_and_source_positions(self):
        with TemporaryDirectory() as t:
            p = Path(t)/"full"
            subprocess.run([sys.executable,"-m","training.balanced_fixture",str(p)],
                           cwd=ROOT, check=True, capture_output=True)
            load=lambda name:json.loads((p/name).read_text(encoding="utf-8"))
            a,b=(inputs.read_files(p/x) for x in ("earlier","current"))
            ca,cb=(load(x+"-controls.json") for x in ("earlier","current"))
            self.assertEqual(ca,cb)
            self.assertTrue(all(int(x["usd"].replace(".",""))>2**64-1 for x in ca.values()))
            truth={(t,op,*k):(i,j) for t,op,k,i,j in load("answer-key.json")["changes"]}
            self.assertEqual(len(truth),14)
            self.assertEqual(findings(a,b,reference_controls=ca,controls=cb),set(truth))
            row=lambda r:int(r["source"].split()[-1])+1 if r else None
            got={(t,op,*k):(row(a),row(b)) for t,op,k,a,b in
                 changes.differences(inputs.parse(a,controls=ca),inputs.parse(b,controls=cb))}
            self.assertEqual(got,truth)

    def test_02_repeat_ids_across_scopes(self):
        rows=[claim(s,b) for s,b in (("A","N"),("A","S"),("B","N"),("B","S"))]
        r=[[s,b,"0007","01","SKU","E","ISSUED","M","10.00",""]
           for s,b in (("A","N"),("A","S"),("B","N"),("B","S"))]
        p=[[s,b,"M","P","10.00"] for s,b in (("A","N"),("A","S"),("B","N"),("B","S"))]
        self.assertEqual(findings(files(rows,r,p),files(rows[:3]+[claim("B","S",amount="10.01")],r,p)),
                         keys(("claims","modified","B","S","0007","01")))

    def test_03_leading_zero_ids(self):
        a,b=([claim(c=c) for c in ids] for ids in (("7","07","007"),("7","0007","007")))
        self.assertEqual(findings(files(a),files(b)),keys(("claims","removed","A","N","07","01"),
                                                        ("claims","added","A","N","0007","01")))

    def test_04_unicode_text_identity(self):
        a=[claim(c="é"),claim(c="e\u0301")]
        b=a[:1]+[claim(c="e\u0301",amount="10.01")]
        self.assertEqual(findings(files(a),files(b)),keys(("claims","modified","A","N","e\u0301","01")))

    def test_05_money_spelling(self):
        a=files([claim(amount="00010.0"),claim(c="B",amount="3")])
        b=files([claim(amount="10.00"),claim(c="B",amount="3.00")])
        self.assertEqual(findings(a,b,reference_controls=controls(a),controls=controls(a)),set())
        with self.assertRaises(ValueError):
            findings(a,files([claim(amount="10.001")]))

    def test_06_first_and_last_at_cap(self):
        rows=[claim(c=f"{n:05}",amount="1.00") for n in range(25000)]
        changed=[claim(c="00000",amount="1.01"),*rows[1:-1],claim(c="24999",amount="0.99")]
        a,b=files(rows),files(changed)
        self.assertEqual(findings(a,b,reference_controls=controls(a),controls=controls(a)),
                         keys(("claims","modified","A","N","00000","01"),
                              ("claims","modified","A","N","24999","01")))

    def test_07_branch_transfer(self):
        a,b=files([claim(),claim("B")]),files([claim(b="S"),claim("B")])
        self.assertEqual(findings(a,b),keys(("claims","removed","A","N","0007","01"),
                                            ("claims","added","A","S","0007","01")))

    def test_08_partial_event_credit(self):
        c=[claim(amount="100.00",sku="SKU")]
        p=[["A","N","M-7","P-1","99.99"]]
        a,b=(files(c,[response("E-1","60.00"),response("E-2",amt)],p)
             for amt in ("40.00","39.99"))
        self.assertEqual(findings(a,b),keys(("responses","modified","A","N","E-2")))
        hits=[x for x in engine.reconcile(inputs.parse(b))["exceptions"]
              if "issued_below_request" in x["flags"]]
        self.assertEqual(len(hits),1)
        self.assertEqual(hits[0]["left_minus_right_usd"],"0.01")
        self.assertEqual(len(set(hits[0]["source_records"])),3)

    def test_09_hold_and_issued_trade(self):
        c=[claim(c=k,amount="25.00",sku="SKU") for k in ("7","8")]
        a,b=(files(c,[response(event,"0.00","",claim_id=k,status="HOLD",reason="For review")
                      if k==hold else response(event,"25.00",claim_id=k)
                      for event,k in (("E1","7"),("E2","8"))]) for hold in ("7","8"))
        self.assertEqual(findings(a,b),keys(("responses","modified","A","N","E1"),
                                           ("responses","modified","A","N","E2")))
        self.assertEqual(controls(a),controls(b))
        report=engine.reconcile(inputs.parse(b))
        self.assertTrue(any("hold" in r["flags"] for r in report["exceptions"]))

    def test_10_posting_memo_not_identity(self):
        a=files([claim()],p=[["A","N","M-7","P-1","10.00"],["A","S","M-7","P-1","10.00"]])
        b=files([claim()],p=[["A","N","M-8","P-1","10.00"],["A","S","M-7","P-1","10.00"]])
        self.assertEqual(findings(a,b),keys(("postings","modified","A","N","P-1")))

    def test_11_duplicate_at_end(self):
        a=files([claim(),claim(b="S"),claim(c="0008")])
        bad=files([claim(),claim(b="S"),claim()])
        with self.assertRaisesRegex(ValueError,"repeated identifier"):
            findings(a,bad,controls=controls(bad))
        self.assertEqual(findings(a,a),set())

    def test_12_headers(self):
        a=files([claim()])
        for data in (encode("claims",[claim()[:-1]],headings=HEAD["claims"][:-1]),
                     encode("claims",[claim()],headings=[*HEAD["claims"][:-2],"requested_usd","requested_usd"])):
            with self.assertRaises(ValueError):
                findings(a,{**a,"claims":data})

    def test_13_recode_without_financial_change(self):
        rows=[claim(),claim(c="08")]
        a,b=files(rows),files(rows[::-1],recode=True)
        self.assertEqual(findings(a,b),set())
        self.assertNotEqual(inputs.parse(a).hashes,inputs.parse(b).hashes)

    def test_14_truncated_quote(self):
        a=files([claim(c=str(n)) for n in range(100)])
        b={**a,"claims":a["claims"]+b'A,N,late,01,"truncated'}
        with self.assertRaises(ValueError):
            findings(a,b)
        self.assertEqual(findings(a,a),set())

    def test_15_invalid_utf8(self):
        a=files([claim(c="test",sku="Café")])
        with self.assertRaises(ValueError):
            findings(a,{**a,"claims":a["claims"].replace(b"\xc3\xa9",b"\xff")})

    def test_16_controls_and_privacy(self):
        a=files([claim()])
        good=controls(a)
        self.assertEqual(findings(a,a,controls=good),set())
        for field,v in (("usd","10.01"),("rows",0)):
            bad=deepcopy(good)
            bad["claims"][field]=v
            with self.assertRaises(ValueError):
                findings(a,a,controls=bad)
        self.run_pilot()

    def test_17_money_rejection(self):
        a=files([claim(amount="1.00")])
        self.assertEqual(findings(a,a),set())
        for value in ("-1.00","1e2","1.001","$1.00"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                findings(a,files([claim(amount=value)]))

    def test_18_mapping_requires_scope_and_usd(self):
        folder=ROOT/"examples"/"accounting"
        raw=accounting.read_files(folder)
        mapping=json.loads((folder/"mapping.json").read_text())
        good=json.loads((ROOT/"examples"/"controls.json").read_text())
        self.assertEqual(len(accounting.load(raw,mapping,controls=good).rows["postings"]),3)
        self.mapping_negative_cases()

    def run_pilot(self):
        subprocess.run([sys.executable,"tools/private_validation_smoke.py"],cwd=ROOT,
                       check=True,timeout=60,capture_output=True)

    def mapping_negative_cases(self):
        raw=files([claim()])
        mapping={t:{k:k for k in HEAD[t]} for t in HEAD}
        raw["postings"]=b"supplier,branch,memo,Posting,posted_usd,currency\nA,N,M1,Yes,10.00,USD\n"
        with self.assertRaisesRegex(ValueError, "needs a source column for posting"):
            accounting.load(raw, mapping)
        raw["postings"]=raw["postings"].replace(b"Posting",b"posting").replace(b"Yes",b"P1")
        self.assertEqual(len(accounting.load(raw,mapping).rows["postings"]),1)
        raw["postings"]=raw["postings"].replace(b"USD",b"EUR")
        with self.assertRaisesRegex(ValueError,"USD"):
            accounting.load(raw, mapping)

    def test_19_evidence_tracks_input_order(self):
        import hashlib
        a=files([claim(),claim(c="0009")])
        b=files([claim(c="0009"),claim()])
        b["claims"]=b["claims"].replace(b"requested_usd\n",b"requested_usd\n\n")
        x,y=(inputs.parse(raw) for raw in (a,b))
        self.assertEqual(changes.changed_keys(x,y),set())
        for batch,raw,position in ((x,a,0),(y,b,1)):
            self.assertEqual(batch.rows["claims"][position]["claim"],"0007")
            self.assertEqual(batch.rows["claims"][position]["source"],f"claims.csv record {position+1}")
            self.assertEqual(batch.hashes["claims.csv"],hashlib.sha256(raw["claims"]).hexdigest())

    def test_20_private_wrong_evidence(self):
        self.run_pilot()

    def test_21_report_formats(self):
        c=[claim(c=str(n),sku='Pipe, & "blue"') for n in range(3)]
        report=engine.reconcile(inputs.parse(files(c)))
        j=json.loads(reports.export(report,"json"))
        self.assertEqual(len(j["exceptions"]),3)
        self.assertEqual({i["left_minus_right_usd"] for i in j["exceptions"]},{"10.00"})
        csv_rows=list(csv.reader(io.StringIO(reports.export(report,"csv").decode("utf-8-sig"))))
        self.assertEqual(sum("10.00" in r for r in csv_rows),3)
        html=reports.export(report,"html").decode()
        self.assertEqual(html.count("<article>"),3)
        self.assertIn('Pipe, & "blue"',unescape(html))

    def test_22_discard_demo(self):
        from rebatecheck.web import Session
        s=Session()
        code,markup=s.change("/demo",{"version":s.version})
        self.assertEqual(code,200)
        self.assertEqual(len(s.report["exceptions"]),3)
        self.assertIn("source records",markup)
        code,markup=s.change("/reset",{"version":s.version})
        self.assertEqual(code,200)
        self.assertIsNone(s.report)
        self.assertIsNone(Session().report)

    def test_23_cli_exit_codes(self):
        raw=files([claim(sku="SKU")],[response("E","10.00")],[["A","N","M-7","P","10.00"]])
        review={**raw,"postings":files()["postings"]}
        invalid={**raw,"claims":b"bad header\n"}
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for expected,data in enumerate((raw,review,invalid)):
                for t,v in data.items():
                    (p/(t+".csv")).write_bytes(v)
                result=subprocess.run([sys.executable,"-m","rebatecheck","check",str(p)],
                                      cwd=ROOT,capture_output=True,timeout=15)
                self.assertEqual(result.returncode,expected,result.stderr)
        self.run_pilot()

    def test_reference_growth_and_reuse_keep_aggregate_cents_exact(self):
        # Exactly represent a total wider than uint64. Reusing current input
        # must not reuse its separate controls or fold the exact high limb.
        rows = [claim(c=f"{i:05d}", amount="9999999999999.99", sku="SKU")
                for i in range(19205)]
        a = files(rows)
        ca = controls(a)
        self.assertGreater(int(ca["claims"]["usd"].replace(".", "")), 2**64)
        self.assertEqual(findings(a, a, reference_controls=ca, controls=ca), set())
        wrong = {**ca, "claims": {**ca["claims"], "usd": ca["claims"]["usd"][:-1] + "0"}}
        self.assertNotEqual(wrong, ca)
        with self.assertRaisesRegex(ValueError, "amount control"):
            findings(a, a, reference_controls=ca, controls=wrong)

    def test_payload_text_exact_across_ascii_unicode_and_csv_escaping(self):
        before_claims = [claim(c="01", sku="a,b"),
                         claim(c="02", sku='a"b'),
                         claim(c="03", sku="Café")]
        after_claims = [claim(c="03", sku="Cafe"),
                        claim(c="02", sku='a"b'),
                        claim(c="01", sku="a,b")]
        before_replies = [response("E1", "1.00", claim_id="001"),
                          response("E2", "1.00", claim_id="ñ")]
        after_replies = [response("E1", "1.00", claim_id="01"),
                         response("E2", "1.00", claim_id="ñ")]
        before_posts = [["A", "N", "Memo", "P1", "1.00"],
                        ["A", "N", "M,2", "P2", "1.00"]]
        after_posts = [["A", "N", "Mémo", "P1", "1.00"],
                       ["A", "N", "M,2", "P2", "1.00"]]
        # Exercise both small and large projected payloads, not merely the
        # ordinary fallback on a test file below accelerator admission.
        extras = [f"load{i:04}" for i in range(2300)]
        claim_filler = [claim(c=k, sku="p" * 128) for k in extras]
        reply_filler = [response(k, "1.00", claim_id="r" * 128) for k in extras]
        posting_filler = [["A", "N", "m" * 128, k, "1.00"] for k in extras]
        a = files(before_claims + claim_filler, before_replies + reply_filler, before_posts + posting_filler)
        b = files(after_claims + claim_filler, after_replies + reply_filler,
                  after_posts + posting_filler, recode=True)
        self.assertTrue(all(len(blob) >= 256 * 1024 for blob in b.values()))
        ca = controls(a)
        self.assertEqual(controls(b), ca)
        self.assertEqual(findings(a, b, reference_controls=ca, controls=ca),
                         {("claims", "modified", "A", "N", "03", "01"),
                          ("responses", "modified", "A", "N", "E1"),
                          ("postings", "modified", "A", "N", "P1")})
        for sku in (" leading", "trailing ", "ASCII\x7f", "x" * 1025):
            invalid = {**b, "claims": encode("claims", [claim(c="01", sku=sku)] + claim_filler, recode=True)}
            with self.assertRaisesRegex(ValueError, "Missing or invalid sku"):
                findings(a, invalid)

    def test_addition_and_removal_with_identical_row_and_amount_controls(self):
        a = files([claim(c="01", sku="SKU"), claim(c="02", sku="SKU")])
        b = files([claim(c="01", sku="SKU"), claim(c="03", sku="SKU")], recode=True)
        expected = {("claims", "added", "A", "N", "03", "01"),
                    ("claims", "removed", "A", "N", "02", "01")}
        ca = controls(a)
        self.assertEqual(controls(b), ca)
        self.assertEqual(findings(a, b, reference_controls=ca, controls=ca), expected)

    def test_scoped_lookup_churn_keeps_removals_and_duplicates_exact(self):
        # More distinct scopes than a small cache, with delimiter-shaped and
        # visually equivalent Unicode scopes, and identical IDs in each.
        scopes = [(f"S{i:03}", "Ω") for i in range(193)]
        scopes += [("A|B", "C"), ("A", "B|C"), ("é", "N"), ("e\u0301", "N")]

        def snapshot(parts, current):
            claims, responses, postings = [], [], []
            for supplier, branch in parts:
                changed = current and (supplier, branch) == ("e\u0301", "N")
                amount = "1.01" if changed else "1.00"
                claims.extend([claim(supplier, branch, "01", amount),
                               [supplier, branch, "01", "02", "OTHER", "2.00"]])
                responses.append([supplier, branch, "01", "01", "SKU", "007",
                                  "ISSUED", "03", amount, ""])
                postings.append([supplier, branch, "03", "0007", amount])
            return files(claims, responses, postings, recode=current), claims

        a, _ = snapshot(scopes, False)
        remaining = [scope for i, scope in enumerate(scopes) if i not in (0, 150)]
        b, claim_rows = snapshot(remaining[::-1] + [("NEW", "Ω")], True)
        truth = set()
        for op, scope in (("removed", scopes[0]), ("removed", scopes[150]), ("added", ("NEW", "Ω")),
                          ("modified", ("e\u0301", "N"))):
            truth.update({("claims", op, *scope, "01", "01"),
                          ("responses", op, *scope, "007"),
                          ("postings", op, *scope, "0007")})
            if op != "modified":
                truth.add(("claims", op, *scope, "01", "02"))
        self.assertEqual(findings(a, b, reference_controls=controls(a), controls=controls(b)), truth)
        for extra in (claim_rows[0], claim_rows[-1]):
            invalid = {**b, "claims": encode("claims", claim_rows + [extra], recode=True)}
            with self.assertRaisesRegex(ValueError, "repeated identifier within supplier and branch"):
                findings(a, invalid)

    def test_28_wide_mapped_projection_keeps_strict_grammar(self):
        headings = [f"vendor_{name}" for name in HEAD["claims"]]
        headings += [f"extra_{i:02}" for i in range(74)]
        mapping = {t: {name: name for name in cols} for t, cols in HEAD.items()}
        mapping["claims"] = dict(zip(HEAD["claims"], headings, strict=False))
        wanted = {("claims", "modified", "A", "N", f"{i:04}", "01")
                  for i in range(30)}
        raw = files()
        a = {**raw, "claims": encode("claims", [
            claim(c=f"{i:04}", amount="10.00") + ["ignored\0suffix"] + ["x" * 60] * 73
            for i in range(256)], headings=headings)}
        b = {**raw, "claims": encode("claims", [
            claim(c=f"{i:04}", amount="10.01" if i < 30 else "10.00")
            + ['ignored, "new"\nline'] + ["y" * 60] * 73
            for i in reversed(range(256))], headings=headings, recode=True)}
        ca = {"claims": {"rows": 256, "usd": "2560.00"},
              "responses": {"rows": 0, "usd": "0.00"},
              "postings": {"rows": 0, "usd": "0.00"}}
        cb = {**ca, "claims": {"rows": 256, "usd": "2560.30"}}
        self.assertEqual(changes.changed_csv_keys(
            a, mapping, b, mapping, reference_controls=ca, controls=cb), wanted)
        # After the reversed header, the first column is ignored. Its
        # malformed quote must still fail; projected amounts cannot save it.
        malformed = {**b, "claims": b["claims"] + b'"unclosed'}
        with self.assertRaisesRegex(ValueError, r"claims\.csv record 257.*unexpected end"):
            changes.changed_csv_keys(a, mapping, malformed, mapping)

    def test_reuse_keeps_current_controls_and_error_order(self):
        a=files([claim()], [response("E","10.00")],[["A","N","M-7","P","10.00"]])
        b={t:bytes(bytearray(raw)) for t,raw in a.items()}
        self.assertEqual(findings(a,b,reference_controls=controls(a),controls=controls(b)),set())
        bad=controls(b)
        bad["claims"]["usd"]="10.01"
        with self.assertRaisesRegex(ValueError,"amount control"):
            findings(a,b,reference_controls=controls(a),controls=bad)
        malformed={**b,"postings":b"broken\n"}
        with self.assertRaisesRegex(ValueError,"column count|needs a source column"):
            findings(a,malformed,reference_controls=controls(a),controls=bad)
        wrong_map={t:{k:k for k in HEAD[t]} for t in HEAD}
        wrong_map["postings"]["posting"]="missing"
        with self.assertRaises(ValueError):
            changes.changed_csv_keys(a,None,b,wrong_map)
