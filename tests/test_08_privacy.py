import contextlib
import io
import json
from hashlib import sha256
from tests.webclient import LocalSession,Page
from tests.test_03_inputs import sample
from rebatecheck.web import MAX_BODY


class PrivateSession(LocalSession):
    def test_local(self):
        self.assertEqual(self.server.server_address[0],'127.0.0.1')
        self.assertEqual(self.headers['Cache-Control'],'no-store')
        self.assertIn("form-action 'self'",self.headers['Content-Security-Policy'])
        self.assertEqual(self.headers['Referrer-Policy'],'same-origin')
        self.assertNotIn(b'<script',self.home)
        self.assertNotIn(b'https://',self.home)
        self.assertNotIn(b'http://',self.home)
        self.request('GET','/',403,headers={'Cookie':''})
        self.request('GET','/',403,headers={'Origin':'https://untrusted.invalid'})
        self.request('GET','/',403,headers={'Host':'outside.invalid'})
        self.request('POST','/demo',403,headers={'Origin':'null'})

    def test_deleted_batch(self):
        r=self.form('/demo',self.home)
        old=Page(r).hrefs[0]
        self.form('/reset',r)
        self.request('GET',old,404)
        self.form('/demo',self.home,409)
        self.assertIsNone(self.server.state.raw)
        self.assertIsNone(self.server.state.report)

    def test_after_invalid_input(self):
        report=self.form('/demo',self.home)
        broken=sample()
        broken['claims']=b''
        self.upload(broken,report,422)
        self.request('GET',Page(report).hrefs[0],404)
        self.assertIsNone(self.server.state.report)

    def test_malformed(self):
        self.request('POST','/upload',400,b'bad',{'Content-Type':'multipart/form-data; boundary=fake'})
        self.request('POST','/upload',413,b'',{'Content-Length':str(MAX_BODY+1)})
        self.request('POST','/fake',404)
        self.request('GET','/download/wrong/review.csv',404)
        self.assertIsNone(self.server.state.report)

    def test_provenance_and_no_log(self):
        raw={k:b.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n') for k,b in sample().items()}
        logs=io.StringIO()
        with contextlib.redirect_stderr(logs):
            page=self.form('/review',self.upload(raw,mapping=b'',policy=b''))
            body=self.download(page,'review.json')
        self.assertEqual(json.loads(body)['input_sha256'],{k+'.csv':sha256(b).hexdigest() for k,b in raw.items()})
        self.assertEqual(logs.getvalue(),'')
        self.assertIsNone(self.server.state.raw)
        self.assertIn('attachment',self.headers['Content-Disposition'])
