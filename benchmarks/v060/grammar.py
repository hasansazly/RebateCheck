"""Differential CSV grammar checks; compare tokenizer rows and diagnostic order."""
import csv
import hashlib
import itertools
import json
import random
from rebatecheck import inputs

def outcome(source):
    rows=[]
    try:
        for row in source: rows.append(row)
    except csv.Error as error:
        return rows,str(error)
    return rows,None

def check(seed):
    rng=random.Random(seed)
    alphabet=('a',',','"','\n','\r','Ω','\x00')
    cases=[''.join(x) for length in range(1,6) for x in itertools.product(alphabet,repeat=length)]
    cases.extend(''.join(rng.choices(alphabet,k=rng.randint(1,120))) for _ in range(1500))
    cases.extend(['"x""y",z\r\n','a,'*100+'b','a'*131073,'é'*131073,
                  'a\r\r\na\n','"a\r\nb",c','"a" ,b','\ufeff','\ufeff\n'])
    digest=hashlib.sha256()
    errors=0
    for text in cases:
        blob=text.encode("utf-8")
        expect=outcome(inputs.reader(blob,"claims"))
        actual=outcome(inputs._source(blob,"claims"))
        if actual!=expect: raise AssertionError((repr(text[:80]),expect[1],actual[1]))
        errors+=bool(expect[1])
        digest.update(json.dumps(expect,ensure_ascii=True).encode())
    previous=csv.field_size_limit()
    try:
        for limit in (-1,0,1,2,4,128):
            csv.field_size_limit(limit)
            for text in ('a,b','\n',',','""','"a""b"','éé','a'*129,'a,b\r\nc,d','"\r\n"'):
                blob=text.encode()
                if outcome(inputs._source(blob,"claims"))!=outcome(inputs.reader(blob,"claims")):
                    raise AssertionError((limit,text))
    finally: csv.field_size_limit(previous)
    return {"cases":len(cases),"errors":errors,"field_limit_cases":54,"digest":digest.hexdigest()}
