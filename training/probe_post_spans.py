"""Audit the experimental posting-span scanner against strict CSV and Decimal.

Requires applying duckdb-post-span-10.patch in a disposable native checkout.
The scan does not replace any runtime path or implement matching.
"""
import csv
import io
import random
from decimal import Decimal
import json
import re

from benchmarks.v090 import study
from rebatecheck import changes, inputs

SEED = "development-training-duckdb-post-span-10"
HEAD = ("supplier", "branch", "memo", "posting", "posted_usd")
LINES = re.compile(rb"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+$")


def strict_rows(blob):
    offset = 0

    def lines():
        nonlocal offset
        blob.decode("utf-8", "strict")  # Same whole-file precondition.
        for line in LINES.finditer(blob):
            first = offset == 0
            offset = line.end()
            yield line[0].decode("utf-8-sig" if first else "utf-8")

    start = 0
    for row in csv.reader(lines(), strict=True):
        yield start, offset, row
        start = offset


def check_fixture(blob, mapping):
    native = inputs._native._post_span_probe
    it = iter(strict_rows(blob))
    _, start, header = next(it)
    indexes = tuple(header.index(mapping.get(name, name)) for name in HEAD)
    accepted = refused = 0
    while start < len(blob):
        end, spans = native(blob, start, csv.field_size_limit(), len(header), indexes)
        if not spans:
            before, start, _ = next(it)
            study.check(before == end, "Refusal consumed input")
            refused += 1
            continue
        for shadow in spans:
            _, start, strict = next(it)
            strict = tuple(strict[j] for j in indexes)
            expected = (*strict[:4], int(Decimal(strict[4])*100))
            study.check(shadow == expected, "Projected row differs")
            accepted += 1
        study.check(end == start, "Accepted span consumed the wrong logical record")
    study.check(next(it, None) is None, "Trailing authoritative records")
    return accepted, refused


def edge_cases():
    native = inputs._native._post_span_probe
    checks = (
        (b'A,B,"M,comma","P","9999999999999.99"\r\n', 131072,
         [('A','B','M,comma','P',999999999999999)]),
        (b'A,B,M,P,00001.9\r', 131072, [('A','B','M','P',190)]),
        (b'A,B,M,P,1', 131072, [('A','B','M','P',100)]),
        (b'A,B,"M""4",P,1\n', 131072, []),
        (b'A,B,"M"x,P,1\n', 131072, []),
        (b'A,B,"M\n,P,1', 131072, []),
        (b'A,B,"M\nN",P,1\n', 131072, []),
        (b'A,B,M,P,1,EXTRA\r\n', 131072, []),
        (b'A,B,M,P\n', 131072, []),
        (b'A,B,M,P,0\n', 131072, []),
        (b'A,B,M,P,1.009\n', 131072, []),
        (b'A,B,M,P,10000000000000\n', 131072, []),
        (b'A,B,M,P,+1\n', 131072, []),
        (b'A,B,M,P, 1\n', 131072, []),
        (b'A,B, M,P,1\n', 131072, []),
        (b'A,B,M ,P,1\n', 131072, []),
        (b'A,B,M\x00,P,1\n', 131072, []),
        (b'A,B,M\x7f,P,1\n', 131072, []),
        ('A,Ω,M,P,1\n'.encode(), 131072, [('A','Ω','M','P',100)]),
        ('A,S\u200b,বাংলা,P,1\n'.encode(), 131072, [('A','S\u200b','বাংলা','P',100)]),
        ('A,\u00a0B,M,P,1\n'.encode(), 131072, []),
        ('A,B,M\u00a0,P,1\n'.encode(), 131072, []),
        ('A,B,M\u0085N,P,1\n'.encode(), 131072, []),
        ('A,B,😀,P,1\n'.encode(), 131072, [('A','B','😀','P',100)]),
        (b'A,B,\xf0\x80,P,1\n', 131072, []),
        (b'A,B,' + ('Ω'*1024).encode() + b',P,1\n', 131072,
         [('A','B','Ω'*1024,'P',100)]),
        (b'A,B,,P,1\n', 131072, []),
        (b'\r\n', 131072, []),
        (b'A,B,MMM,P,1\n', 2, []),
        (b'A,B,' + b'M'*1025 + b',P,1\n', 131072, []),
    )
    for blob, limit, expected in checks:
        study.check(native(blob,0,limit,5,tuple(range(5))) ==
                    (len(blob) if expected else 0, expected), "Unexpected admission or resume offset")
    header = b'Amount,Other,Posting,Memo,Branch,Supplier\r\n'
    good = b'1,"ignored\r\n""line""",P,M,B,A\r\n'
    bad = b'1,"ignored"x,P,M,B,A\r\n'
    layout = (5,4,3,2,0)
    for data, limit in ((header+good+bad,131072),(header+good,3)):
        end, rows = native(data,len(header),limit,6,layout)
        study.check((end,rows) == ((len(header)+len(good), [('A','B','M','P',100)])
                    if limit>3 else (len(header), [])), "Ignored field grammar and limit")
    for bad_map in ((5,4,3,3,0), (5,4,3,2,-1), (6,4,3,2,0)):
        try:
            native(header+good,len(header),131072,6,bad_map)
        except ValueError:
            pass
        else:
            raise AssertionError("Invalid layout accepted")
    return len(checks) + 5



def generated_layouts():
    rng = random.Random(int.from_bytes(SEED.encode(), "big"))
    totals = [0, 0]
    texts = ("ASCII", "01", "A,B", "A|B", "বাংলা", "😀", "S\u200b",
             'Quoted "identity"', "a,b,c", "A B", chr(92), "Å", "A\u030a")
    for i in range(64):
        order = list(HEAD)+["Ignored note", "Other"]
        rng.shuffle(order)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, quoting=csv.QUOTE_ALL if i%2 else csv.QUOTE_MINIMAL)
        writer.writerow(order)
        for j in range(33):
            values = {name: rng.choice(texts) for name in HEAD}
            values["posting"] += str(j)
            values["posted_usd"] = ("9999999999999.99", "000037.10", "1.2", "100")[j%4]
            values["Ignored note"] = 'Ignored,"quoted"\r\nfield'
            values["Other"] = "Ignored\x00"
            writer.writerow(values[name] for name in order)
        blob = buffer.getvalue().encode("utf-8-sig" if i%3==0 else "utf-8")
        for j, n in enumerate(check_fixture(blob, {})):
            totals[j] += n
    study.check(sum(totals)==64*33 and min(totals)>0, "Incomplete generated audit")
    return dict(generated_layouts=64, accepted=totals[0], refused=totals[1])


def main():
    print(json.dumps(dict(edge_cases=edge_cases(),**generated_layouts())))
    for profile in study.PROFILES:
        a, ma, b, mb, truth = study.c.profiles(SEED, profile)
        case = a,ma,b,mb
        study.check(study.c.oracle(*case) == changes.changed_csv_keys(*case) == truth,
                    "Unmodified reconciliation and independent change oracle disagree")
        sides = {}
        for label, files, mapping in (("reference",a,ma),("current",b,mb)):
            count, refused = check_fixture(files["postings"], (mapping or {}).get("postings", {}))
            sides[label] = dict(accepted=count, refused=refused)
        print(json.dumps(dict(seed=SEED,profile=profile,exact_changes=len(truth),**sides)))


if __name__ == "__main__":
    main()
