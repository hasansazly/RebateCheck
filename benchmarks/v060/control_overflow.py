"""Additional exact aggregate overflow regression (not a speed target)."""
from rebatecheck import inputs,changes
from decimal import Decimal
from unittest.mock import patch

def check():
    header=b"supplier,branch,claim,line,sku,requested_usd\n"
    value=b"9999999999999.99"
    rows=[b"S,B,C"+str(i).encode()+b",1,X,"+value+b"\n" for i in range(25000)]
    raw={"claims":header+b"".join(rows),
         "responses":b"supplier,branch,claim,line,sku,event,status,memo,issued_usd,reason\n",
         "postings":b"supplier,branch,memo,posting,posted_usd\n"}
    total=Decimal(value.decode())*25000
    assert int(total*100)>2**64
    controls={t:{"rows":0,"usd":"0.00"} for t in raw}
    controls["claims"]={"rows":25000,"usd":format(total,".2f")}
    new=dict(raw,claims=raw["claims"].replace(value,b"9999999999999.98",1))
    cb={t:dict(v) for t,v in controls.items()}
    cb["claims"]["usd"]=format(total-Decimal("0.01"),".2f")
    expected={("claims","modified","S","B","C0","1")}
    for native in (inputs._native,None):
        with patch.object(inputs,"_native",native):
            assert changes.changed_csv_keys(raw,None,new,None,reference_controls=controls,controls=cb)==expected
            try: changes.changed_csv_keys(raw,None,new,None,reference_controls=controls,controls=controls)
            except ValueError as e:
                assert str(e)==f'claims.csv amount control expected {controls["claims"]["usd"]}, read {cb["claims"]["usd"]}'
            else: raise AssertionError("Incorrect aggregate accepted")
    return {"aggregate_cents":int(total*100),"changed":1}
