from pathlib import Path
import unittest
from rebatecheck import inputs as inp
from benchmarks.protocol import raw_files


def base():
    return dict(zip(inp.FIELDS,[[["S","A","1","01","X","2"]],[["S","A","1","01","X","E","ISSUED","M","2",""]],[["S","A","M","P","2"]]]))


def sample():
    return inp.read_files(Path(inp.__file__).with_name('sample'))


class Inputs(unittest.TestCase):
    def test_mapping(self):
        raw=sample()
        expected=inp.parse(raw)
        saved=raw.copy()
        raw['claims']=b'\xef\xbb\xbf'+raw['claims'].replace(b'claim,',b'Claim ID,')
        with self.assertRaisesRegex(ValueError,'claim'):
            inp.parse(raw)
        mapping=inp.default_mapping(inp.headers(raw))
        mapping['claims']['claim']='Claim ID'
        out=inp.parse(raw,mapping)
        self.assertEqual(out.rows,expected.rows)
        self.assertNotEqual(out.hashes,expected.hashes)
        self.assertEqual(saved,sample())
        self.assertEqual(out.rows['claims'][0]['claim'],'001')
        self.assertEqual(out.rows['claims'][0]['amount'],120000)
        mapping['claims']['line']='Claim ID'
        with self.assertRaisesRegex(ValueError,'once'):
            inp.parse(raw,mapping)

    def test_reordered_and_extras(self):
        data=sample()
        rows=data['claims'].decode().splitlines()
        data['claims']='\n'.join('z'+str(i)+','+','.join(reversed(x.split(','))) for i,x in enumerate(rows)).encode()
        with self.assertRaises(ValueError):
            inp.parse(data)
        actual=inp.parse(data,inp.default_mapping(inp.headers(data)))
        self.assertEqual(actual.rows,inp.parse(sample()).rows)

    def test_invalid_fields(self):
        for before,after in [(b'claim,',b'line,'),(b'claim,',b','),(b'001',b'\xff'),
                             (b'NE,001',b'NE'),(b'LAMP',b' LAMP'),(b'LAMP',b'\x00')]:
            with self.subTest(value=after),self.assertRaises(ValueError):
                raw=sample()
                raw['claims']=raw['claims'].replace(before,after,1)
                inp.parse(raw)

    def test_duplicates(self):
        for table in raw_files(base()):
            raw=sample()
            raw[table]+=b'\n'+raw[table].splitlines()[1]
            with self.assertRaisesRegex(ValueError,'record .*repeated'):
                inp.parse(raw)

    def test_cents(self):
        for val in ('-5','0.012','1e2','1.','1,333','0','-0','NaN','+2','99999999999999.99'):
            rows=base()
            rows['claims'][0][-1]=val
            with self.assertRaisesRegex(ValueError,'claims.csv record 1'):
                inp.parse(raw_files(rows))
        self.assertEqual(inp.cents('9999999999999.99'),999999999999999)

    def test_status_and_headers(self):
        for status,memo,amt,reason in [('PAID','x','1',''),('HOLD','','0',''),('REJECTED','x','0','r'),('ISSUED','','2','')]:
            original=base()
            original['responses'][0][6:]=[status,memo,amt,reason]
            with self.assertRaisesRegex(ValueError,'responses.csv record 1'):
                inp.parse(raw_files(original))
        for key,value in [('claims',b''),('postings',b'x'*(inp.MAX_FILE+1))]:
            with self.assertRaises(ValueError):
                inp.headers({**sample(),key:value})

    def test_control_code_boundaries(self):
        for s in ['\0','A\tB','AB\x1f','\x7f','X\x9f','\ud800']:
            self.assertFalse(inp.clean(s))
        for s in ['XY','Δώρο','বাংলা','商品']:
            self.assertTrue(inp.clean(s))
