"""Fictional flat accounting tables, mixed formats and strict failure cases."""
import csv
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from rebatecheck import inputs, engine, reports
from tests.test_03_inputs import sample
from tests.webclient import LocalSession, Page

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'examples/accounting'


def mixed():
    return {path.stem: path.read_bytes() for path in DEMO.iterdir()
            if path.suffix in ('.tsv', '.xlsx')}


def rewrite(blob, name, old, new):
    stream = io.BytesIO()
    with ZipFile(io.BytesIO(blob)) as source, ZipFile(stream, 'w') as dest:
        for item in source.namelist():
            data = source.read(item)
            if item == name:
                assert old in data
                data = data.replace(old, new, 1)
            dest.writestr(item, data)
    return stream.getvalue()


def command(*args):
    return subprocess.run([sys.executable, '-B', '-m', 'rebatecheck', *args],
                          cwd=ROOT, capture_output=True, timeout=15)


class Imports(unittest.TestCase):
    def test_review_before_comparison(self):
        draft = command('suggest', DEMO)
        self.assertEqual(draft.returncode, 0, draft.stderr)
        self.assertEqual(json.loads(draft.stdout)['claims']['supplier'], 'Vendor ID')
        refused = command('check', DEMO, '--accounting')
        self.assertEqual((refused.returncode, refused.stdout), (2, b''))
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'confirmed.json'
            p.write_bytes(draft.stdout)
            run = command('check', DEMO, '--accounting', '--mapping', p,
                          '--controls', ROOT/'examples/controls.json', '--largest-first')
            self.assertEqual(run.returncode, 1, run.stderr)
            r = json.loads(run.stdout)
            self.assertEqual(r['totals_usd']['requested'], '3300.00')
            self.assertEqual(len(r['exceptions']), 3)
            self.assertEqual(r['exceptions'][0]['left_minus_right_usd'], '750.00')
            self.assertEqual(r['exceptions'][0]['key'][-2:], ['001', '03'])
            self.assertIn('claims.xlsx row 4', r['exceptions'][0]['source_records'])

    def test_no_silent_ambiguity(self):
        from rebatecheck import accounting as a
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'supplier,', b'Vendor ID,Supplier ID,')
        self.assertEqual(a.suggest(a.headers(raw))['claims']['supplier'], '')
        with self.assertRaises(ValueError):
            a.load(raw, a.suggest(a.headers(raw)))

    def test_mixed_exact(self):
        from rebatecheck import accounting as a
        raw = mixed()
        batch = a.load(raw, a.suggest(a.headers(raw)))
        self.assertEqual(batch.hashes, {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in DEMO.iterdir() if p.suffix in ('.xlsx', '.tsv')})
        old = inputs.parse(sample())
        r = engine.reconcile(batch, reference=old)
        self.assertEqual(r['reference']['changes'], 0)
        self.assertEqual(r['totals_usd'], engine.reconcile(old)['totals_usd'])
        self.assertEqual(batch.rows['claims'][0]['amount'], 120000)
        self.assertEqual(batch.rows['claims'][0]['line'], '01')
        for fmt in ('json', 'html', 'csv'):
            self.assertIn(batch.hashes['claims.xlsx'].encode(), reports.export(r, fmt))

    def test_reject_unsafe_sheet(self):
        from rebatecheck import accounting as a
        raw = mixed()
        plan = a.suggest(a.headers(raw))
        for old, new in [(b'<v>1200</v>', b'<f>1+1</f><v>2</v>'),
                         (b'<v>1200</v>', b'<v>1200.00000000001</v>'),
                         (b'<row r="2"', b'<row hidden="1" r="2"'),
                         (b'<c r="C2" t="inlineStr"><is><t>001</t></is></c>',
                          b'<c r="C2" t="n"><v>1</v></c>')]:
            bad = rewrite(raw['claims'], 'xl/worksheets/sheet1.xml', old, new)
            with self.subTest(new=new), self.assertRaises(ValueError):
                a.load(dict(raw, claims=bad), plan)


class AccountingHTTP(LocalSession):
    def test_confirm_and_download(self):
        form = self.upload(mixed(), accounting='yes')
        self.assertEqual(Page(form).selected['claims.claim'], 'Claim No')
        self.form('/review', form, 422)
        page = self.form('/review', form, confirm='yes', order='largest')
        result = json.loads(self.download(page, 'review.json'))
        self.assertEqual(result['exceptions'][0]['left_minus_right_usd'], '750.00')
        self.assertIn(b'claims.xlsx row 4', self.download(page, 'review.csv'))
        self.assertIn(b'Posting missing', self.download(page, 'review.html'))
        self.form('/reset', page)
        self.assertIsNone(self.server.state.raw)

    def test_compare_two_layouts(self):
        files = mixed()
        files.update({'ref_'+k:v for k, v in sample().items()})
        step = self.upload(files, accounting='yes')
        result = self.form('/review', step, confirm='yes')
        r = json.loads(self.download(result, 'review.json'))
        self.assertEqual(r['reference']['changes'], 0)
        self.assertEqual(r['rows'], r['reference']['rows'])
        self.assertIn('claims.csv', r['reference']['input_sha256'])
        self.assertIn('postings.xlsx', r['input_sha256'])

    def test_controls_stop_and_invalidate(self):
        demo = self.form('/demo', self.home)
        url = Page(demo).hrefs[0]
        step = self.upload(mixed(), page=demo, accounting='yes', controls=b'{}')
        invalid = self.form('/review', step, 422, confirm='yes')
        self.assertNotIn(b'No differences found', invalid)
        self.assertIsNone(self.server.state.report)
        self.request('GET', url, 404)

    def test_untrusted_header_and_bad_mapping(self):
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'supplier,', b'<img src=x>,')
        form = self.upload(raw, accounting='yes')
        self.assertNotIn(b'<img src=x>', form)
        self.assertIn(b'&lt;img src=x&gt;', form)
        self.form('/review', form, 422, confirm='yes', **{'claims.supplier':'claim'})
        self.assertIsNone(self.server.state.report)


class ExportChecks(unittest.TestCase):
    def load(self, raw, controls=None):
        from rebatecheck import accounting as a
        return a.load(raw, a.suggest(a.headers(raw)), controls=controls)

    def test_separators_and_cents(self):
        for sep in (',', ';', '\t'):
            raw = {}
            for t, blob in sample().items():
                rows = list(csv.reader(io.StringIO(blob.decode())))
                out = io.StringIO(newline='')
                writer = csv.writer(out, delimiter=sep)
                writer.writerow(rows[0])
                writer.writerow([])
                for r in rows[1:]:
                    if t=='claims' and r[-1]=='1200.00':
                        r[-1] = '$1,200.00'
                    writer.writerow(r)
                raw[t] = out.getvalue().encode('utf-8-sig')
            claims = self.load(raw).rows['claims']
            self.assertEqual(claims[0]['amount'], 120000)
            self.assertTrue(claims[0]['source'].endswith('row 3'))
            self.assertEqual(claims[0]['claim'], '001')

    def test_reject_bad_money_and_currency(self):
        for value in (b'-1', b'(23.00)', b'0', b'01,00.00', b'1,200', b'1.234,56',
                      b'1e3', b'$ 300', b'12.000', b'99999999999999.11', b'=2+1'):
            raw = mixed()
            raw['responses'] = raw['responses'].replace(b'$1,200.00', value)
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.load(raw)
        raw = mixed()
        raw['postings'] = rewrite(raw['postings'], 'xl/sharedStrings.xml', b'>USD<', b'>EUR<')
        with self.assertRaisesRegex(ValueError,'currency'):
            self.load(raw)

    def test_invalid_books(self):
        raw = mixed()
        for value in (b'PK\x03\x04invalid',
                      rewrite(raw['claims'], 'xl/workbook.xml', b'state="visible"', b'state="hidden"'),
                      rewrite(raw['claims'], 'xl/worksheets/sheet1.xml', b'<worksheet ', b'<!DOCTYPE x><worksheet '),
                      rewrite(raw['claims'], 'xl/worksheets/sheet1.xml', b'<row r="3"', b'<row r="2"'),
                      rewrite(raw['claims'], 'xl/styles.xml', b'numFmtId="4"', b'numFmtId="14"'),
                      rewrite(raw['claims'], 'xl/_rels/workbook.xml.rels', b' Target=', b' TargetMode="External" Target=')):
            with self.assertRaises(ValueError):
                self.load(dict(raw, claims=value))

    def test_duplicate_id_and_cross_branch(self):
        raw = mixed()
        self.assertEqual(len(self.load(raw).rows['claims']), 5)
        raw['responses'] = raw['responses'].replace(b'R2', b'R1')
        with self.assertRaisesRegex(ValueError, 'responses.tsv row 3.*repeated identifier'):
            self.load(raw)

    def test_nonstandard_is_opt_in(self):
        result = command('check', DEMO)
        self.assertEqual((result.returncode, result.stdout), (2, b''))
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'1200.00', b'"$1,200.00"')
        with self.assertRaises(ValueError):
            inputs.parse(raw)
        self.assertEqual(self.load(raw).rows['claims'][0]['amount'], 120000)

    def test_duplicate_file_is_ambiguous(self):
        from rebatecheck import accounting as a
        with tempfile.TemporaryDirectory() as tmp:
            for name, raw in sample().items():
                (Path(tmp)/(name+'.csv')).write_bytes(raw)
            (Path(tmp)/'claims.xlsx').write_bytes(mixed()['claims'])
            with self.assertRaisesRegex(ValueError, 'just one'):
                a.read_files(tmp)

    def test_clean_and_partial(self):
        from tests.test_03_inputs import base
        from benchmarks.protocol import raw_files
        data = base()
        self.assertEqual(engine.reconcile(self.load(raw_files(data)))['exceptions'], [])
        data['postings'][0][-1]='1.75'
        result = engine.reconcile(self.load(raw_files(data)))
        self.assertEqual(result['exceptions'][0]['flags'], ['posted_below_memo'])
        self.assertEqual(result['exceptions'][0]['left_minus_right_usd'], '0.25')

    def test_unchanged_release(self):
        from benchmarks.v080 import history
        with history.checkout() as root:
            self.assertEqual((root/'benchmarks/v070/RESULTS.sha256').read_bytes(),
                             (ROOT/'benchmarks/v070/RESULTS.sha256').read_bytes())
            self.assertEqual((root/'rebatecheck/engine.py').read_bytes(),
                             (ROOT/'rebatecheck/engine.py').read_bytes())

    def test_template_roundtrip(self):
        from rebatecheck import accounting as a
        for template in ('quickbooks', 'netsuite', 'sap'):
            mapping = json.loads((ROOT/'examples/templates'/(template+'.json')).read_bytes())
            raw = {}
            for table, source in sample().items():
                output = io.StringIO(newline='')
                writer = csv.writer(output)
                data = csv.reader(io.StringIO(source.decode()))
                writer.writerow([mapping[table][k] for k in next(data)])
                writer.writerows(data)
                raw[table] = output.getvalue().encode()
            result = engine.reconcile(a.load(raw, mapping), reference=inputs.parse(sample()))
            self.assertEqual(result['reference']['changes'], 0)
            self.assertEqual(len(result['exceptions']), 3)

    def test_duplicate_header_misplaced_mapping(self):
        from rebatecheck import accounting as a
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'claim,', b'Line,')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            a.headers(raw)
        raw = mixed()
        plan = a.suggest(a.headers(raw))
        plan['postings']['branch'] = 'Currency'
        with self.assertRaisesRegex(ValueError,'Currency'):
            a.load(raw, plan)

    def test_large_amount_and_change(self):
        from rebatecheck import accounting as a
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'1200.00', b'"$9,999,999,999,999.99"')
        b = self.load(raw)
        self.assertEqual(b.rows['claims'][0]['amount'], 999999999999999)
        r = a.prioritize(engine.reconcile(b, reference=self.load(mixed())))
        self.assertEqual(r['reference']['changes'], 1)
        self.assertEqual(r['exceptions'][0]['left_minus_right_usd'], '9999999998799.99')
        self.assertIn('Reference claims.xlsx row 2', reports.flat(r))


class ReleaseAcceptance(unittest.TestCase):
    def verify(self, expected, controls=None):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'review.json'
            p.write_text(json.dumps(expected), encoding='utf-8')
            c = Path(tmp)/'counts.json'
            if controls is None:
                controls = json.loads((ROOT/'examples/controls.json').read_bytes())
            c.write_text(json.dumps(controls), encoding='utf-8')
            result = command('verify-import', DEMO, '--mapping', DEMO/'mapping.json',
                             '--controls', c, '--expected', p)
            for text in (b'CR02', b'M1', b'claims.xlsx', b'750.00', tmp.encode()):
                self.assertNotIn(text, result.stdout+result.stderr)
            return result

    def test_match_with_three_findings(self):
        result = self.verify(json.loads((DEMO/'expected.json').read_bytes()))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {'result':'MATCH', 'expected':3,
                                                     'actual':3, 'missing':0, 'unexpected':0})

    def test_changed_evidence_or_amount(self):
        for key, value in [('source_records', ['responses.tsv row 2']),
                           ('flags',['no_response']), ('left_usd','199.00'),
                           ('left_minus_right_usd','199.00'), ('key',['M1','NE','CR02'])]:
            spec = json.loads((DEMO/'expected.json').read_bytes())
            spec['findings'][0][key] = value
            result = self.verify(spec)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(json.loads(result.stdout)['missing'], 1)
            self.assertEqual(json.loads(result.stdout)['unexpected'], 1)

    def test_missing_or_extra_findings(self):
        spec = json.loads((DEMO/'expected.json').read_bytes())
        for expected in ([], spec['findings'][:-1], spec['findings']*2):
            result = self.verify({'findings':expected})
            self.assertNotEqual(result.returncode, 0)
            if not expected:
                self.assertEqual(json.loads(result.stdout)['unexpected'], 3)

    def test_invalid_and_controls(self):
        spec = json.loads((DEMO/'expected.json').read_bytes())
        controls = json.loads((ROOT/'examples/controls.json').read_bytes())
        controls['claims']['usd'] = '750.00'
        for result in (self.verify(spec, controls), self.verify({'findings': [None]}),
                       self.verify({}), self.verify({'findings': 'wrong'})):
            self.assertEqual((result.returncode, result.stdout), (2, b''))
            self.assertEqual(json.loads(result.stderr)['result'], 'INVALID_BATCH')

    def test_quoted_punctuation(self):
        from rebatecheck import accounting as a
        raw = sample()
        raw['claims'] = raw['claims'].replace(b'claim,', b'"Claim; Ref",')
        heads = a.headers(raw)
        mapping = a.suggest(heads)
        mapping['claims']['claim'] = 'Claim; Ref'
        self.assertEqual(a.load(raw, mapping).rows['claims'][0]['claim'], '001')
        with self.assertRaises(ValueError):
            a.kind(b'Vendor,Branch;Amount\n')

    def test_default_hidden_rows(self):
        from rebatecheck import accounting as a
        raw = mixed()
        raw['claims'] = rewrite(raw['claims'], 'xl/worksheets/sheet1.xml',
                                b'<sheetFormatPr ', b'<sheetFormatPr zeroHeight="1" ')
        with self.assertRaises(ValueError):
            a.headers(raw)


class VendorSafeguards(unittest.TestCase):
    def test_posting_flag_is_not_an_id(self):
        from rebatecheck import accounting as a
        raw = sample()
        raw['postings'] = (b'Vendor,Date,Transaction Type,Num,Posting,Memo/Description,Full name,Amount\n'
                           b'Example,2026-01-02,Vendor Credit,12,Yes,Text,AP,2.00\n')
        self.assertEqual(a.suggest(a.headers(raw))['postings']['posting'], '')
        raw['postings'] = b'supplier,branch,memo,posting,posted_usd\nS,A,M,Yes,2.00\n'
        with self.assertRaisesRegex(ValueError,'posting ID'):
            a.load(raw, a.suggest(a.headers(raw)))

    def test_document_currency_aliases(self):
        from rebatecheck import accounting as a
        for name in ('DocumentCurrency','Document Currency','TXN_CURRENCY_CD','CurrencyRef.value'):
            raw = sample()
            row = 'supplier,branch,memo,posting,posted_usd,'+name+'\nS,A,M,J1,2.00,EUR\n'
            raw['postings'] = row.encode()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'currency'):
                a.load(raw, a.suggest(a.headers(raw)))
            raw['postings'] = row.replace('EUR','USD').encode()
            self.assertEqual(a.load(raw, a.suggest(a.headers(raw))).rows['postings'][0]['amount'], 200)

    def test_filter_noncredit_rows(self):
        from rebatecheck import accounting as a
        for header, bad, good in [('Transaction Type','Bill','Vendor Credit'),
                                  ('Transaction Type','Bill Payment','Bill Credit'),
                                  ('SupplierInvoiceIsCreditMemo','','X')]:
            raw = sample()
            row = 'supplier,branch,memo,Posting ID,posted_usd,'+header+'\nS,A,M,J1,2.00,'
            raw['postings'] = (row+bad+'\n').encode()
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, 'credit'):
                a.load(raw, a.suggest(a.headers(raw)))
            raw['postings'] = (row+good+'\n').encode()
            self.assertEqual(a.load(raw, a.suggest(a.headers(raw))).rows['postings'][0]['amount'], 200)
