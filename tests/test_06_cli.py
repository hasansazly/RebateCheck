import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests.test_03_inputs import base, sample
from benchmarks.protocol import raw_files


class CLI(unittest.TestCase):
    def call(self, raw, *args):
        with tempfile.TemporaryDirectory() as folder:
            for name,b in raw.items():
                (Path(folder)/(name+'.csv')).write_bytes(b)
            p=subprocess.run([sys.executable,'-B','-m','rebatecheck','check',folder,*args],
                             capture_output=True,timeout=15)
            self.assertEqual(raw,{f.stem:f.read_bytes() for f in Path(folder).glob('*.csv')})
            return p.returncode,p.stdout.decode(),p.stderr.decode()

    def test_codes(self):
        for code,data in [(1,sample()),(0,raw_files(base()))]:
            status,out,err=self.call(data)
            self.assertEqual((status,err),(code,''),err)
            self.assertEqual(bool(json.loads(out)['exceptions']),bool(code))
        code,out,err=self.call({'claims':b'wrong'})
        self.assertEqual((code,out),(2,''))
        self.assertEqual(json.loads(err)['result'],'INVALID_BATCH')

    def test_formats(self):
        code,out,err=self.call(sample(),'--format','csv')
        self.assertEqual(code,1,err)
        rows=list(csv.DictReader(io.StringIO(out)))
        self.assertEqual(len(rows),3)
        self.assertEqual(rows[0]['left_minus_right_usd'],'200.00')
        self.assertIn('claims.csv record 2',rows[0]['evidence'])
        self.assertEqual(len(rows[0]['claims_sha256']),64)
        _,html,_=self.call(sample(),'--format','html')
        self.assertIn('claims.csv record 2',html)
        self.assertIn('3,300.00',html)
        self.assertNotIn('http://',html)
        self.assertNotIn('<script',html)

    def test_escaping_and_unicode(self):
        data=base()
        data['responses'][0][-1]='=1+1 <script>alert(1)</script> Ω'
        data['claims'][0][0]='=USER'
        raw=raw_files(data)
        _,html,_=self.call(raw,'--format','html')
        self.assertIn('Ω',html)
        self.assertNotIn('<script>',html)
        _,rows,_=self.call(raw,'--format','csv')
        self.assertIn("'=USER",rows)
        _,raw_json,_=self.call(raw)
        self.assertIn('=USER',[i['key'][0] for i in json.loads(raw_json)['exceptions']])

    def test_configs(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'map.json'
            q=Path(td)/'policy.json'
            from rebatecheck.inputs import FIELDS
            mapping={t:{k:k for k in keys} for t,keys in FIELDS.items()}
            mapping['claims']['claim']='ClaimRef'
            p.write_text(json.dumps(mapping))
            q.write_text('{"S":["approved"]}')
            a=base()
            a['responses'][0][-1]='approved'
            blobs=raw_files(a)
            blobs['claims']=blobs['claims'].replace(b'claim,',b'ClaimRef,')
            code,out,err=self.call(blobs,'--mapping',str(p),'--policy',str(q))
            self.assertEqual(code,0,err)
            self.assertEqual(json.loads(out)['approved_note_events'],1)
