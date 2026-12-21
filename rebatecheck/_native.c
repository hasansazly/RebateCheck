/* Optional CPython accelerator. MIT; original RebateCheck implementation.
 * Python validates whole-file UTF-8, headers/mappings and computes SHA-256.
 * The bounded tokenizer delegates unusual CSV syntax to the strict reader.
 * The GIL is held; objects are owned/borrowed using the public C API.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include <stddef.h>
#include "_tokenizer.h"

typedef struct {
    const char *name;
    int n, money, nk, keys[4];
    unsigned keymask;
    const char *fields[10];
} Schema;
static const Schema schemas[] = {
    {"claims",6,5,4,{0,1,2,3},15u,{"supplier","branch","claim","line","sku","requested_usd"}},
    {"responses",10,8,3,{0,1,5},35u,{"supplier","branch","claim","line","sku","event","status","memo","issued_usd","reason"}},
    {"postings",5,4,3,{0,1,3},11u,{"supplier","branch","memo","posting","posted_usd"}}
};

static int bad(PyObject *table, Py_ssize_t record, const char *message) {
    PyErr_Format(PyExc_ValueError,"%U.csv record %zd %c %s",table,record,0x2014,message);
    return -1;
}

/* Equivalent to nonempty && len<=1024 && strip==self && no CONTROL match.
 * Python isprintable implies no CONTROL match; nonprintable Unicode outside
 * CONTROL is intentionally permitted, as in the reference implementation.
 */
static int text_ok(PyObject *v, int optional) {
    Py_ssize_t n=PyUnicode_GET_LENGTH(v);
    if (!n) return optional;
    if (n>1024) return 0;
    if(PyUnicode_IS_ASCII(v)) {
        const Py_UCS1 *p=PyUnicode_1BYTE_DATA(v);
        if(p[0]==' ' || p[n-1]==' ') return 0;
        for(Py_ssize_t i=0;i<n;i++) if(p[i]<32 || p[i]==127) return 0;
        return 1;
    }
    int kind=PyUnicode_KIND(v);
    const void *data=PyUnicode_DATA(v);
    if (Py_UNICODE_ISSPACE(PyUnicode_READ(kind,data,0)) ||
        Py_UNICODE_ISSPACE(PyUnicode_READ(kind,data,n-1))) return 0;
    for (Py_ssize_t i=0;i<n;i++) {
        Py_UCS4 ch=PyUnicode_READ(kind,data,i);
        if (ch<32 || (ch>=127 && ch<=159) || (ch>=0xd800 && ch<=0xdfff)) return 0;
    }
    return 1;
}

/* Exact unsigned ASCII dollars, 1..13 integer digits, optional 1..2 decimals.
 * Single amount fits 10^15 cents; aggregate controls are Python arbitrary ints.
 */
static int raw_amount_cents(const unsigned char *p, Py_ssize_t n, unsigned long long *result) {
    if(n<1 || n>16) return 0;
    unsigned long long whole=0,frac=0;
    Py_ssize_t i=0;
    while(i<n && p[i]>='0' && p[i]<='9') {
        if(i>=13) return 0;
        whole=whole*10+(p[i++]-'0');
    }
    if(!i) return 0;
    if(i<n) {
        if(p[i++]!='.' || n-i<1 || n-i>2) return 0;
        Py_ssize_t count=n-i;
        for(;i<n;i++) {
            if(p[i]<'0' || p[i]>'9') return 0;
            frac=frac*10+(p[i]-'0');
        }
        if(count==1) frac*=10;
    }
    *result=whole*100+frac;
    return 1;
}

#include "_post_span.h"
#include "_post_match.h"

static int amount_cents(PyObject *v, unsigned long long *result) {
    return PyUnicode_IS_ASCII(v) && raw_amount_cents(PyUnicode_1BYTE_DATA(v),PyUnicode_GET_LENGTH(v),result);
}

static PyObject *identity(const Schema *s, PyObject **fields) {
    PyObject *key=PyTuple_New(s->nk);
    if(!key) return NULL;
    for(int i=0;i<s->nk;i++) PyTuple_SET_ITEM(key,i,Py_NewRef(fields[s->keys[i]]));
    return key;
}

/* Exact scoped bucket lookup. Cache hits require both owned object
 * identities; all cache misses use full Unicode pair equality in PyDict.
 * At most 128 dedicated groups are allocated per table; the remaining
 * scopes share a flat dictionary of full exact keys under the None sentinel. */
#define SCOPE_CACHE 64u
#define SCOPE_LIMIT 128
typedef struct { PyObject *pair, *bucket; } ScopeEntry;

static PyObject *scope_bucket(PyObject *index, PyObject *supplier, PyObject *branch,
                              ScopeEntry *cache, PyObject **overflow, int create) {
    const unsigned slot=(unsigned)(((uintptr_t)supplier>>4)^((uintptr_t)branch>>6))&(SCOPE_CACHE-1u);
    ScopeEntry *entry=cache+slot;
    if(entry->pair && supplier==PyTuple_GET_ITEM(entry->pair,0) &&
                      branch==PyTuple_GET_ITEM(entry->pair,1)) return entry->bucket;
    PyObject *pair=PyTuple_Pack(2,supplier,branch);
    if(!pair) return NULL;
    PyObject *bucket=PyDict_GetItemWithError(index,pair);
    if(!bucket && !PyErr_Occurred()) {
        if(*overflow) {
            bucket=*overflow;
        } else if(create) {
            int full=PyDict_Size(index)>=SCOPE_LIMIT;
            PyObject *fresh=PyDict_New();
            if(fresh) {
                bucket=PyDict_SetDefault(index,full?Py_None:pair,fresh);
                Py_DECREF(fresh);
                if(full && bucket) *overflow=bucket;
            }
        }
    }
    if(bucket && !PyDict_CheckExact(bucket)) {
        PyErr_SetString(PyExc_ValueError,"Invalid scoped index bucket");
    }
    if(PyErr_Occurred()) {Py_DECREF(pair);return NULL;}
    Py_XDECREF(entry->pair);Py_XDECREF(entry->bucket);
    entry->pair=pair;entry->bucket=Py_XNewRef(bucket);
    return bucket;
}

static PyObject *local_identity(const Schema *s, PyObject **fields) {
    if(s->nk==3) return Py_NewRef(fields[s->keys[2]]);
    return PyTuple_Pack(2,fields[s->keys[2]],fields[s->keys[3]]);
}

static PyObject *scoped_identity(const Schema *s, PyObject *scope, PyObject *local) {
    if(s->nk==3 && PyUnicode_CheckExact(local))
        return PyTuple_Pack(3,PyTuple_GET_ITEM(scope,0),PyTuple_GET_ITEM(scope,1),local);
    if(s->nk==4 && PyTuple_CheckExact(local) && PyTuple_GET_SIZE(local)==2)
        return PyTuple_Pack(4,PyTuple_GET_ITEM(scope,0),PyTuple_GET_ITEM(scope,1),
                              PyTuple_GET_ITEM(local,0),PyTuple_GET_ITEM(local,1));
    PyErr_SetString(PyExc_ValueError,"Invalid local identity");
    return NULL;
}

/* Compact index values keep exact cents unboxed and the seen bit inline.
 * The variable-size object owns only non-key text references, plus the
 * amount position for Python's independent control summation. */
typedef struct {
    PyObject_VAR_HEAD
    unsigned long long amount;
    int money_index, seen;
    PyObject *texts[1];
} CompactRow;

static void compact_dealloc(CompactRow *row) {
    for(Py_ssize_t i=0;i<Py_SIZE(row);i++) Py_XDECREF(row->texts[i]);
    Py_TYPE(row)->tp_free((PyObject*)row);
}
static Py_ssize_t compact_len(PyObject *obj) {return Py_SIZE(obj)+2;}
static PyObject *compact_item(PyObject *obj, Py_ssize_t i) {
    CompactRow *row=(CompactRow*)obj;
    if(i<0 || i>=compact_len(obj)) {
        PyErr_SetString(PyExc_IndexError,"compact row index"); return NULL;
    }
    if(i==row->money_index) return PyLong_FromUnsignedLongLong(row->amount);
    if(i==Py_SIZE(row)+1) return PyBool_FromLong(row->seen);
    return Py_NewRef(row->texts[i-(i>row->money_index)]);
}
static PyObject *compact_compare(PyObject *a, PyObject *b, int op);
static PySequenceMethods compact_seq={
    .sq_length=compact_len, .sq_item=compact_item
};
static PyTypeObject CompactType={
    PyVarObject_HEAD_INIT(NULL,0)
    .tp_name="rebatecheck._native.CompactRow",
    .tp_basicsize=offsetof(CompactRow,texts), .tp_itemsize=sizeof(PyObject*),
    .tp_flags=Py_TPFLAGS_DEFAULT,
    .tp_dealloc=(destructor)compact_dealloc,
    .tp_as_sequence=&compact_seq,
    .tp_richcompare=compact_compare
};
static PyObject *compact_compare(PyObject *a, PyObject *b, int op) {
    if(Py_TYPE(a)!=&CompactType || Py_TYPE(b)!=&CompactType ||
       (op!=Py_EQ && op!=Py_NE)) Py_RETURN_NOTIMPLEMENTED;
    CompactRow *x=(CompactRow*)a,*y=(CompactRow*)b;
    int equal=Py_SIZE(x)==Py_SIZE(y) && x->amount==y->amount &&
              x->money_index==y->money_index && x->seen==y->seen;
    for(Py_ssize_t i=0;equal && i<Py_SIZE(x);i++) {
        equal=PyObject_RichCompareBool(x->texts[i],y->texts[i],Py_EQ);
        if(equal<0) return NULL;
    }
    return PyBool_FromLong(op==Py_EQ?equal:!equal);
}
static PyObject *payload(const Schema *s, PyObject **fields, unsigned long long amount) {
    CompactRow *out=PyObject_NewVar(CompactRow,&CompactType,s->n-s->nk-1);
    if(!out) return NULL;
    out->amount=amount;out->seen=0;out->money_index=-1;
    int j=0;
    for(int i=0;i<s->n;i++) {
        if(s->keymask & (1u<<i)) continue;
        if(i==s->money) out->money_index=j;
        else out->texts[j++]=Py_NewRef(fields[i]);
    }
    return (PyObject*)out;
}

/* records(reader, table, width, projection, max_rows, csv_error, compact)
 * compact=True returns a unique-key map of typed non-key payloads; otherwise
 * returns dictionaries identical to the public Python Batch representation.
 */
static int emit(PyObject *result, PyObject *table, PyObject *action, PyObject *key);

/* For key-only comparisons, compare current rows against the validated prior
 * index during ingestion. Avoid building a second payload dictionary.
 * The seen set still validates all duplicate identities; all changes are local
 * until both complete inputs have passed validation.
 */
static PyObject *records(PyObject *self, PyObject *args) {
    PyObject *source,*table,*projection,*csv_error,*iterator=NULL;
    PyObject *prior=Py_None,*findings=Py_None,*known=Py_None,*added=NULL,*modified=NULL,*removed=NULL;
    PyObject *out=NULL,*ids=NULL,*template=NULL,*amount_key=NULL,*source_key=NULL;
    PyObject *field_names[10]={NULL};
    PyObject *row=NULL,*key=NULL,*local=NULL,*money=NULL,*item=NULL,*source_value=NULL;
    ScopeEntry scope_cache[SCOPE_CACHE]={{NULL,NULL}};
    PyObject *overflow=NULL;
    Py_ssize_t width,max_rows,count=0;
    int compact,kind=-1,indices[10]={0},summarize=0;
    uint64_t total_lo=0,total_hi=0;
    if(!PyArg_ParseTuple(args,"OUnOnOp|OOOp",&source,&table,&width,&projection,&max_rows,&csv_error,&compact,&prior,&findings,&known,&summarize)) return NULL;
    int streaming=prior!=Py_None;
    if(known!=Py_None && !PyDict_CheckExact(known)) {
        PyErr_SetString(PyExc_ValueError,"Invalid local text cache");return NULL;
    }
    if(streaming && (!compact || !PyDict_CheckExact(prior) || !PySet_CheckExact(findings))) {
        PyErr_SetString(PyExc_ValueError,"Invalid native comparison context");return NULL;
    }
    for(int i=0;i<3;i++)
        if(PyUnicode_CompareWithASCIIString(table,schemas[i].name)==0) kind=i;
    if(kind<0 || width<1 || width>80 || max_rows<0 || max_rows>25000 || !PyExceptionClass_Check(csv_error)) {
        PyErr_SetString(PyExc_ValueError,"Invalid native record schema"); return NULL;
    }
    const Schema *s=&schemas[kind];
    if(!PyTuple_CheckExact(projection) || PyTuple_GET_SIZE(projection)!=s->n) {
        PyErr_SetString(PyExc_ValueError,"Invalid native projection"); return NULL;
    }
    for(int i=0;i<s->n;i++) {
        Py_ssize_t n=PyLong_AsSsize_t(PyTuple_GET_ITEM(projection,i));
        if(n<0 || n>=width || PyErr_Occurred()) {
            if(!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError,"Invalid native column index");
            return NULL;
        }
        for(int j=0;j<i;j++) if(indices[j]==n) {
            PyErr_SetString(PyExc_ValueError,"Invalid repeated native column index");return NULL;
        }
        indices[i]=(int)n;
    }
    TokenReader *token=Py_TYPE(source)==&TokenType?(TokenReader*)source:NULL;
    if(token) {
        token->projected=1;token->width=(int)width;token->money_col=indices[s->money];
        token->compact=compact;token->field_count=s->n;
        memset(token->project,0,sizeof(token->project));
        for(int i=0;i<s->n;i++) {token->project[indices[i]]=1;token->out_index[indices[i]]=i;}
    }
    iterator=PyObject_GetIter(source);
    out=streaming?PySet_New(NULL):(compact?PyDict_New():PyList_New(0));
    if(streaming) {
        added=PyUnicode_FromString("added");modified=PyUnicode_FromString("modified");removed=PyUnicode_FromString("removed");
        if(!added || !modified || !removed) goto fail;
    }
    if(!iterator || !out) goto fail;
    if(streaming) {
        overflow=PyDict_GetItemWithError(prior,Py_None);
        if(!overflow && PyErr_Occurred()) goto fail;
        if(overflow && !PyDict_CheckExact(overflow)) {
            PyErr_SetString(PyExc_ValueError,"Invalid scoped index overflow");
            goto fail;
        }
    }
    if(!compact) {
        ids=PySet_New(NULL); template=PyDict_New();
        amount_key=PyUnicode_FromString("amount"); source_key=PyUnicode_FromString("source");
        if(!ids || !template || !amount_key || !source_key) goto fail;
        for(int i=0;i<s->n;i++) {
            if(i==s->money) continue;
            field_names[i]=PyUnicode_FromString(s->fields[i]);
            if(!field_names[i] || PyDict_SetItem(template,field_names[i],Py_None)<0) goto fail;
        }
        if(PyDict_SetItem(template,amount_key,Py_None)<0 || PyDict_SetItem(template,source_key,Py_None)<0) goto fail;
    }
    while((row=PyIter_Next(iterator))) {
        if(!PyList_CheckExact(row)) {
            PyErr_SetString(PyExc_TypeError,"Native CSV reader requires lists"); goto fail;
        }
        Py_ssize_t size=PyList_GET_SIZE(row);
        if(!size) {Py_CLEAR(row);continue;}
        if(count>=max_rows) {bad(table,count+1,"More than 25,000 records");goto fail;}
        int projected=compact && token && token->has_valid;
        if(size!=(projected?s->n:width)) {bad(table,count+1,"Column count differs from header");goto fail;}
        PyObject *fields[10]={NULL};
        unsigned long long amount=0;
        for(int i=0;i<s->n;i++) {
            PyObject *v=PyList_GET_ITEM(row,projected?i:indices[i]);
            fields[i]=v;
            if(i==s->money && projected) {
                if(!token->money_valid) {bad(table,count+1,"Expected unsigned USD with up to two decimals");goto fail;}
                amount=token->money_amount;
                continue;
            }
            if(!PyUnicode_CheckExact(v)) {PyErr_SetString(PyExc_TypeError,"Native CSV field requires text");goto fail;}
            if(i==s->money) {
                if(!amount_cents(v,&amount)) {bad(table,count+1,"Expected unsigned USD with up to two decimals");goto fail;}
            } else {
                // Scope/attributes are often repeated. A bounded per-operation
                // dictionary canonicalizes only already validated nonempty
                // strings, never IDs with usually unique event/posting values.
                int optional=kind==1 && (i==7 || i==9);
                Py_ssize_t n=PyUnicode_GET_LENGTH(v);
                if(token && token->has_valid) {
                    if(!(token->valid[indices[i]] || (optional && !n))) {
                        PyErr_Format(PyExc_ValueError,"%U.csv record %zd %c Missing or invalid %s",table,count+1,0x2014,s->fields[i]);
                        goto fail;
                    }
                    continue;
                }
                int cache=known!=Py_None && n>0 && n<=128 &&
                    (i<2 || (kind==0 && (i==3 || i==4)) ||
                     (kind==1 && (i==3 || i==4 || i==6 || i==7 || i==9)) ||
                     (kind==2 && i==2));
                if(cache) {
                    PyObject *cached=PyDict_GetItemWithError(known,v);
                    if(cached) {fields[i]=cached;continue;}
                    if(PyErr_Occurred()) goto fail;
                }
                if(!text_ok(v,optional)) {
                    PyErr_Format(PyExc_ValueError,"%U.csv record %zd %c Missing or invalid %s",table,count+1,0x2014,s->fields[i]);
                    goto fail;
                }
                if(cache && PyDict_Size(known)<4096 && PyDict_SetItem(known,v,v)<0) goto fail;
            }
        }
        if(kind==1) {
            if(PyUnicode_CompareWithASCIIString(fields[6],"ISSUED")==0) {
                if(!PyUnicode_GET_LENGTH(fields[7]) || !amount) {
                    bad(table,count+1,"Issued credit needs a memo and positive amount");goto fail;
                }
            } else if(PyUnicode_CompareWithASCIIString(fields[6],"HOLD")==0 ||
                      PyUnicode_CompareWithASCIIString(fields[6],"REJECTED")==0) {
                if(PyUnicode_GET_LENGTH(fields[7]) || amount || !PyUnicode_GET_LENGTH(fields[9])) {
                    bad(table,count+1,"Held or rejected lines require a reason, no memo and zero issued");goto fail;
                }
            } else {bad(table,count+1,"Unsupported status, expected ISSUED, HOLD or REJECTED");goto fail;}
        } else if(!amount) {bad(table,count+1,"Use positive amounts");goto fail;}
        PyObject *bucket=NULL;
        if(compact) {
            bucket=scope_bucket(streaming?prior:out,fields[0],fields[1],scope_cache,&overflow,!streaming);
            if(!bucket && PyErr_Occurred()) goto fail;
            if(bucket) {
                local=bucket==overflow?identity(s,fields):local_identity(s,fields);
                if(!local) goto fail;
            }
        } else {
            key=identity(s,fields);
            if(!key) goto fail;
        }
        if(streaming) {
            PyObject *old=bucket?PyDict_GetItemWithError(bucket,local):NULL;
            if(!old) {
                if(PyErr_Occurred()) goto fail;
                key=identity(s,fields);
                if(!key) goto fail;
                // Unmatched additions alone need a separate uniqueness set.
                Py_ssize_t size=PySet_GET_SIZE(out);
                if(PySet_Add(out,key)<0) goto fail;
                if(PySet_GET_SIZE(out)!=size+1) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
                if(emit(findings,table,added,key)<0) goto fail;
            } else {
                if(Py_TYPE(old)!=&CompactType || Py_SIZE(old)!=s->n-s->nk-1) {
                    PyErr_SetString(PyExc_ValueError,"Invalid prior payload");goto fail;
                }
                CompactRow *previous=(CompactRow*)old;
                if(previous->seen) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
                previous->seen=1;
                int j=0, same=previous->amount==amount;
                for(int i=0;same && i<s->n;i++) {
                    if((s->keymask & (1u<<i)) || i==s->money) continue;
                    int eq=PyObject_RichCompareBool(previous->texts[j++],fields[i],Py_EQ);
                    if(eq<0) goto fail;
                    same=eq;
                }
                if(!same) {
                    key=bucket==overflow?Py_NewRef(local):identity(s,fields);
                    if(!key || emit(findings,table,modified,key)<0) goto fail;
                }
            }
            if(summarize) {
                total_lo+=(uint64_t)amount;
                if(total_lo<(uint64_t)amount) total_hi++;
            }
            count++;Py_CLEAR(row);Py_CLEAR(key);Py_CLEAR(local);continue;
        }
        if(compact) {
            item=payload(s,fields,amount);
            if(!item) goto fail;
            PyObject *entry=PyDict_SetDefault(bucket,local,item);
            if(!entry) goto fail;
            if(entry!=item) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
        } else {
            money=PyLong_FromUnsignedLongLong(amount);
            if(!money) goto fail;
            if(PySet_Add(ids,key)<0) goto fail;
            if(PySet_GET_SIZE(ids)!=count+1) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
            item=PyDict_Copy(template);
            if(!item) goto fail;
            for(int i=0;i<s->n;i++) {
                if(i!=s->money && PyDict_SetItem(item,field_names[i],fields[i])<0) goto fail;
            }
            source_value=PyUnicode_FromFormat("%U.csv record %zd",table,count+1);
            if(!source_value || PyDict_SetItem(item,amount_key,money)<0 ||
               PyDict_SetItem(item,source_key,source_value)<0 || PyList_Append(out,item)<0) goto fail;
            Py_CLEAR(source_value);
        }
        count++;
        Py_CLEAR(row);Py_CLEAR(key);Py_CLEAR(local);Py_CLEAR(money);Py_CLEAR(item);
    }
    if(PyErr_Occurred()) {
        if(PyErr_ExceptionMatches(csv_error)) {
            PyObject *type=NULL,*value=NULL,*tb=NULL;
            PyErr_Fetch(&type,&value,&tb);
            PyErr_NormalizeException(&type,&value,&tb);
            PyObject *message=value?PyObject_Str(value):NULL;
            if(message) {
                PyErr_Format(PyExc_ValueError,"%U.csv record %zd %c %U",table,count+1,0x2014,message);
                Py_DECREF(message);
            }
            Py_XDECREF(type);Py_XDECREF(value);Py_XDECREF(tb);
        }
        goto fail;
    }
    if(streaming) {
        Py_ssize_t pos=0;PyObject *scope,*bucket;
        while(PyDict_Next(prior,&pos,&scope,&bucket)) {
            if((scope!=Py_None && (!PyTuple_CheckExact(scope) || PyTuple_GET_SIZE(scope)!=2))
               || !PyDict_CheckExact(bucket)) {
                PyErr_SetString(PyExc_ValueError,"Invalid scoped index");goto fail;
            }
            Py_ssize_t member=0;PyObject *k,*value;
            while(PyDict_Next(bucket,&member,&k,&value)) {
                if(Py_TYPE(value)!=&CompactType || Py_SIZE(value)!=s->n-s->nk-1) {
                    PyErr_SetString(PyExc_ValueError,"Invalid prior payload");goto fail;
                }
                if(!((CompactRow*)value)->seen) {
                    key=scope==Py_None?Py_NewRef(k):scoped_identity(s,scope,k);
                    if(!key || emit(findings,table,removed,key)<0) goto fail;
                    Py_CLEAR(key);
                }
            }
        }
        Py_CLEAR(out);
        out=summarize?Py_BuildValue("(nKK)",count,(unsigned long long)total_hi,(unsigned long long)total_lo):PyLong_FromSsize_t(count);
        if(!out) goto fail;
    }
    goto cleanup;
fail:
    Py_CLEAR(out);
cleanup:
    Py_XDECREF(row);Py_XDECREF(key);Py_XDECREF(local);Py_XDECREF(money);Py_XDECREF(item);Py_XDECREF(source_value);
    Py_XDECREF(added);Py_XDECREF(modified);Py_XDECREF(removed);
    Py_XDECREF(iterator);Py_XDECREF(ids);Py_XDECREF(template);Py_XDECREF(amount_key);Py_XDECREF(source_key);
    for(unsigned i=0;i<SCOPE_CACHE;i++) {
        Py_XDECREF(scope_cache[i].pair);Py_XDECREF(scope_cache[i].bucket);
    }
    for(int i=0;i<10;i++) Py_XDECREF(field_names[i]);
    return out;
}

static int emit(PyObject *result, PyObject *table, PyObject *action, PyObject *key) {
    if(!PyTuple_CheckExact(key)) {PyErr_SetString(PyExc_TypeError,"Expected an identity tuple");return -1;}
    Py_ssize_t n=PyTuple_GET_SIZE(key);
    if(n<1 || n>4) {PyErr_SetString(PyExc_ValueError,"Invalid identity size");return -1;}
    PyObject *entry=PyTuple_New(n+2);
    if(!entry) return -1;
    PyTuple_SET_ITEM(entry,0,Py_NewRef(table));PyTuple_SET_ITEM(entry,1,Py_NewRef(action));
    for(Py_ssize_t i=0;i<n;i++) PyTuple_SET_ITEM(entry,i+2,Py_NewRef(PyTuple_GET_ITEM(key,i)));
    int status=PySet_Add(result,entry);
    Py_DECREF(entry);
    return status;
}

static PyObject *indexed_diff(PyObject *self,PyObject *args) {
    PyObject *before,*after,*out=NULL,*add=NULL,*remove=NULL,*modified=NULL;
    if(!PyArg_ParseTuple(args,"O!O!",&PyDict_Type,&before,&PyDict_Type,&after)) return NULL;
    out=PySet_New(NULL);add=PyUnicode_FromString("added");remove=PyUnicode_FromString("removed");modified=PyUnicode_FromString("modified");
    if(!out || !add || !remove || !modified) goto fail;
    Py_ssize_t pos=0;PyObject *table,*left;
    while(PyDict_Next(before,&pos,&table,&left)) {
        PyObject *right=PyDict_GetItemWithError(after,table);
        if(!right || !PyDict_CheckExact(left) || !PyDict_CheckExact(right)) {
            if(!PyErr_Occurred()) PyErr_SetString(PyExc_ValueError,"Invalid indexed tables");
            goto fail;
        }
        Py_ssize_t i=0;PyObject *key,*value;
        while(PyDict_Next(right,&i,&key,&value)) {
            PyObject *old=PyDict_GetItemWithError(left,key);
            if(!old) {
                if(PyErr_Occurred() || emit(out,table,add,key)<0) goto fail;
            } else {
                int equal=PyObject_RichCompareBool(old,value,Py_EQ);
                if(equal<0 || (!equal && emit(out,table,modified,key)<0)) goto fail;
            }
        }
        i=0;
        while(PyDict_Next(left,&i,&key,&value)) {
            int found=PyDict_Contains(right,key);
            if(found<0 || (!found && emit(out,table,remove,key)<0)) goto fail;
        }
    }
    goto cleanup;
fail:
    Py_CLEAR(out);
cleanup:
    Py_XDECREF(add);Py_XDECREF(remove);Py_XDECREF(modified);
    return out;
}

/* Match validated rows without creating Python generator frames per change.
   Preserve current-row order, followed by untouched reference insertion order.
   Keys/payload getters are the same Python itemgetters as the fallback. */
static int report_change(PyObject *out, PyObject *table, PyObject *action,
                         PyObject *key, PyObject *old, PyObject *row) {
    PyObject *entry=PyTuple_Pack(5,table,action,key,old,row);
    if(!entry) return -1;
    int status=PyList_Append(out,entry);
    Py_DECREF(entry);
    return status;
}
static PyObject *table_differences(PyObject *self, PyObject *args) {
    PyObject *table,*left,*right,*identity,*payload;
    PyObject *remaining=NULL,*out=NULL,*add=NULL,*modify=NULL,*remove=NULL;
    PyObject *key=NULL,*oldvalue=NULL,*value=NULL;
    if(!PyArg_ParseTuple(args,"O!O!O!OO",&PyUnicode_Type,&table,
                        &PyList_Type,&left,&PyList_Type,&right,&identity,&payload)) return NULL;
    remaining=PyDict_New();out=PyList_New(0);
    add=PyUnicode_FromString("added");modify=PyUnicode_FromString("modified");remove=PyUnicode_FromString("removed");
    if(!remaining || !out || !add || !modify || !remove) goto fail;
    for(Py_ssize_t i=0;i<PyList_GET_SIZE(left);i++) {
        PyObject *row=PyList_GET_ITEM(left,i);
        key=PyObject_CallOneArg(identity,row);
        if(!key || PyDict_SetItem(remaining,key,row)<0) goto fail;
        Py_CLEAR(key);
    }
    for(Py_ssize_t i=0;i<PyList_GET_SIZE(right);i++) {
        PyObject *row=PyList_GET_ITEM(right,i);
        key=PyObject_CallOneArg(identity,row);
        if(!key) goto fail;
        PyObject *old=PyDict_GetItemWithError(remaining,key);
        if(!old) {
            if(PyErr_Occurred() || report_change(out,table,add,key,Py_None,row)<0) goto fail;
        } else {
            oldvalue=PyObject_CallOneArg(payload,old);
            if(!oldvalue) goto fail;
            value=PyObject_CallOneArg(payload,row);
            if(!value) goto fail;
            int equal=PyObject_RichCompareBool(oldvalue,value,Py_EQ);
            if(equal<0 || (!equal && report_change(out,table,modify,key,old,row)<0)) goto fail;
            Py_CLEAR(oldvalue);Py_CLEAR(value);
            if(PyDict_DelItem(remaining,key)<0) goto fail;
        }
        Py_CLEAR(key);
    }
    Py_ssize_t pos=0;PyObject *restkey,*restrow;
    while(PyDict_Next(remaining,&pos,&restkey,&restrow)) {
        if(report_change(out,table,remove,restkey,restrow,Py_None)<0) goto fail;
    }
    goto cleanup;
fail:
    Py_CLEAR(out);
cleanup:
    Py_XDECREF(remaining);Py_XDECREF(add);Py_XDECREF(modify);Py_XDECREF(remove);
    Py_XDECREF(key);Py_XDECREF(value);Py_XDECREF(oldvalue);
    return out;
}

static PyMethodDef methods[]={
    {"tokenize",tokenize,METH_VARARGS,"Bounded streaming CSV tokenizer"},
    {"_post_span_probe",post_span_probe,METH_VARARGS,"Development-only projected posting span probe"},
    {"_posting_index",post_index,METH_VARARGS,"Experimental native posting index"},
    {"_posting_compare",post_compare,METH_VARARGS,"Experimental native posting comparison"},
    {"records",records,METH_VARARGS,"Validate CSV rows into evidence or compact key maps"},
    {"indexed_diff",indexed_diff,METH_VARARGS,"Compare validated key maps"},
    {"table_differences",table_differences,METH_VARARGS,"Match rows while preserving complete evidence"},
    {NULL,NULL,0,NULL}
};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_native","Optional strict RebateCheck accelerator",-1,methods};
PyMODINIT_FUNC PyInit__native(void) {if(PyType_Ready(&TokenType)<0 || PyType_Ready(&CompactType)<0) return NULL; return PyModule_Create(&module);}
