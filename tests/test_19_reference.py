import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from benchmarks.protocol import raw_files
from benchmarks.v030 import challenge as c
from rebatecheck.reports import export
from tests.test_03_inputs import base, sample
from tests.test_18_changes import compare
from tests.webclient import LocalSession, Page


def earlier(a):
    return {"ref_"+name: blob for name,blob in a.items()}


class WebReference(LocalSession):
    def test_demo(self):
        self.assertIn(b"Run one-cent demo", self.home)
        review = self.form("/cent",self.home)
        self.assertIn(b"2 items need review", review)
        self.assertIn(b"2 record changes", review)
        self.assertIn(b"Reference postings.csv record 1",review)
        self.assertIn(b"Current postings.csv record 2",review)
        self.assertIn(b"posted_usd",review)
        self.assertIn(b"$74.99", review)
        self.assertIn(b"$75.00", review)
        self.assertIn(b"Control totals matched", review)
        self.assertIn(b"Earlier",self.download(review,"review.html"))
        data = json.loads(self.download(review,"review.json"))
        self.assertEqual(set(data["totals_usd"].values()), {"100.00"})
        self.assertEqual(data["reference"]["changes"],2)
        self.assertEqual(data["exceptions"][0]["left_minus_right_usd"],"0.01")

    def test_upload_mapping_and_reset(self):
        a,b,labels=c.pair("form", 32, ["product","event_id"])
        a["claims"]=a["claims"].replace(b"claim,",b"Old Claim,")
        step = self.upload(b,**earlier(a))
        self.assertIn(b"Earlier export",step)
        bad = self.form("/review",step,422)
        self.assertIn(b"Earlier export",bad)
        self.assertNotIn(b"/download/",bad)
        page = self.form("/review",bad,**{"ref_claims.claim":"Old Claim"})
        result = json.loads(self.download(page,"review.json"))
        self.assertEqual(result["reference"]["changes"],len(labels))
        self.assertEqual(result["reference"]["mapping"]["claims"]["claim"], "Old Claim")
        self.assertEqual(result["reference"]["input_sha256"]["claims.csv"],sha256(a["claims"]).hexdigest())
        self.assertIsNone(self.server.state.ref_raw)
        self.assertIsNone(self.server.state.raw)
        home = self.form("/reset",page)
        self.assertIsNone(self.server.state.ref_mapping)
        self.request("GET",Page(page).hrefs[0],404)
        clean = self.form("/review",self.upload(b,page=home))
        self.assertNotIn(b"record changes",clean)

    def test_unselected_browser_files(self):
        fields = {"version": Page(self.home).hidden["version"].encode(), **sample()}
        for name in ("ref_claims","ref_responses","ref_postings","mapping","policy","controls"):
            fields[name] = b""
        body = bytearray()
        for name, value in fields.items():
            file = ('; filename="x.csv"' if value else '; filename=""') if name != "version" else ""
            header = f'--qa\r\nContent-Disposition: form-data; name="{name}"{file}\r\n\r\n'
            body.extend(header.encode()+value+b"\r\n")
        body.extend(b"--qa--\r\n")
        step = self.request("POST","/upload",200,bytes(body),{"Content-Type":"multipart/form-data; boundary=qa"})
        self.assertIsNone(self.server.state.ref_raw)
        page = self.form("/review",step)
        report = json.loads(self.download(page,"review.json"))
        self.assertNotIn("reference",report)
        self.assertEqual(len(report["exceptions"]),3)

    def test_partial_or_empty_reference(self):
        for files in ({"ref_claims":sample()["claims"]},{**earlier(sample()),"ref_claims":b""}):
            error = self.upload(sample(),page=self.request("GET","/"),expected=422,**files)
            self.assertNotIn(b"/download/",error)
            self.assertIsNone(self.server.state.ref_raw)
            self.assertIsNone(self.server.state.raw)
            self.assertIsNone(self.server.state.report)

    def test_invalid_reference_data(self):
        a=sample()
        a["postings"] += b"\r\n" + a["postings"].splitlines()[1]
        step = self.upload(sample(),**earlier(a))
        err = self.form("/review",step,422)
        self.assertIn(b"Earlier export",err)
        self.assertIn(b"repeated identifier",err)
        self.assertIsNone(self.server.state.report)

    def test_cosmetic_and_pagination(self):
        a,b,_=c.pair("clean",32,[])
        page = self.form("/review",self.upload(b,**earlier(a)))
        self.assertIn(b"No differences found",page)
        self.assertIn(b"0 record changes",page)
        home = self.form("/reset",page)
        a,b,truth=c.pair("dense", 256, ["supplier"]*32)
        page = self.form("/review",self.upload(b,page=home,**earlier(a)))
        self.assertEqual(page.count(b"<article>"),50)
        self.assertIn(b"Page 1 of 4",page)
        rows=list(csv.DictReader(io.StringIO(self.download(page,"review.csv").decode())))
        self.assertEqual(len(rows),len(truth))
        self.assertEqual({r["action"] for r in rows},{"added","removed"})


class ReferenceReports(unittest.TestCase):
    def test_escape_and_type(self):
        a,b=base(),base()
        b["responses"][0][5]='=X<script>'
        b["postings"][0][3]='@new'
        r=compare(raw_files(a),raw_files(b))
        html=export(r,"html")
        self.assertNotIn(b"<script>",html)
        self.assertIn(b"&lt;script&gt;",html)
        self.assertIn(b"Posting",html)
        self.assertIn(b"Event",html)
        entries=list(csv.DictReader(io.StringIO(export(r,"csv").decode())))
        for row in entries:
            self.assertEqual(row["memo"],"")
            self.assertEqual(row["reference_claims_sha256"],r["reference"]["input_sha256"]["claims.csv"])
        self.assertIn("'=X<script>",[row["event"] for row in entries])
        self.assertIn("'@new",[row["posting"] for row in entries])

    def test_cli_formats(self):
        a,b,truth=c.pair("export", 8, ["event_line"])
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            for name,data in (("old",a),("new",b)):
                (d/name).mkdir()
                for table,raw in data.items():
                    (d/name/(table+".csv")).write_bytes(raw)
            for fmt in ("json","csv","html"):
                p=subprocess.run([sys.executable,"-m","rebatecheck","check",d/"new","--against",d/"old",
                                  "--format",fmt],capture_output=True,timeout=10)
                self.assertEqual(p.returncode,1,p.stderr)
                self.assertEqual(p.stdout,export(compare(a,b),fmt))
            self.assertEqual(len(truth),2)
