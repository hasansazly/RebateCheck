"""Optional 25,000-row Excel fixture check. Requires XlsxWriter only to generate an input."""
import xlsxwriter, io, sys, hashlib,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from rebatecheck import accounting, inputs,engine
buf=io.BytesIO()
b=xlsxwriter.Workbook(buf, {'constant_memory':True})
s=b.add_worksheet('Claims')
s.write_row(0,0,inputs.FIELDS['claims'])
for i in range(25000):
    s.write_row(i+1,0,['S','NE',str(i).zfill(6),'01','SKU',1200.01])
b.close()
raw={'claims':buf.getvalue()}
for t in ('responses','postings'):
    raw[t]=(','.join(inputs.FIELDS[t])+'\n').encode()
controls={'claims':{'rows':25000,'usd':'30000250.00'},**{t:{'rows':0,'usd':'0.00'} for t in ('responses','postings')}}
batch=accounting.load(raw, accounting.suggest(accounting.headers(raw)), controls=controls)
r=engine.reconcile(batch)
assert len(r['exceptions'])==25000
assert r['exceptions'][0]['key']==['S','NE','000000','01']
assert r['exceptions'][-1]['source_records']==['claims.xlsx row 25001']
assert r['input_sha256']['claims.xlsx']==hashlib.sha256(raw['claims']).hexdigest()
assert all(item['flags']==['no_response'] for item in r['exceptions'])
print('25,000 XLSX claims, exact USD 30000250.00, 25,000 expected missing responses, identifiers, final source location and hash passed')
