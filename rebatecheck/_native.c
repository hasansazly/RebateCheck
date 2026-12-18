/* Optional CPython accelerator. MIT; original RebateCheck implementation.
 * CSV tokenization, UTF-8 decoding, header/mapping validation and hashes stay
 * in Python's standard-library path. No raw buffer parsing or external libs.
 * The GIL is held; every object is owned/borrowed using the public C API.
 */
#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <stdint.h>
#include "_tokenizer.h"

typedef struct {
    const char *name;
    int n, money, nk, keys[4];
    const char *fields[10];
} Schema;
static const Schema schemas[] = {
    {"claims",6,5,4,{0,1,2,3},{"supplier","branch","claim","line","sku","requested_usd"}},
    {"responses",10,8,3,{0,1,5},{"supplier","branch","claim","line","sku","event","status","memo","issued_usd","reason"}},
    {"postings",5,4,3,{0,1,3},{"supplier","branch","memo","posting","posted_usd"}}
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
static int amount_cents(PyObject *v, unsigned long long *result) {
    Py_ssize_t n=PyUnicode_GET_LENGTH(v);
    if (!PyUnicode_IS_ASCII(v) || n<1 || n>16) return 0;
    const Py_UCS1 *p=PyUnicode_1BYTE_DATA(v);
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

static PyObject *identity(const Schema *s, PyObject **fields) {
    PyObject *key=PyTuple_New(s->nk);
    if(!key) return NULL;
    for(int i=0;i<s->nk;i++) PyTuple_SET_ITEM(key,i,Py_NewRef(fields[s->keys[i]]));
    return key;
}

static PyObject *payload(const Schema *s, PyObject **fields, PyObject *money) {
    PyObject *out=PyList_New(s->n-s->nk+1);
    if(!out) return NULL;
    int j=0;
    for(int i=0;i<s->n;i++) {
        int is_key=0;
        for(int k=0;k<s->nk;k++) if(i==s->keys[k]) is_key=1;
        if(!is_key) PyList_SET_ITEM(out,j++,Py_NewRef(i==s->money?money:fields[i]));
    }
    PyList_SET_ITEM(out,j,Py_NewRef(Py_False)); // local reference-side seen bit
    return out;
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
    PyObject *row=NULL,*key=NULL,*money=NULL,*item=NULL,*source_value=NULL;
    Py_ssize_t width,max_rows,count=0;
    int compact,kind=-1,indices[10],summarize=0;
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
        memset(token->project,0,sizeof(token->project));
        for(int i=0;i<s->n;i++) token->project[indices[i]]=1;
    }
    iterator=PyObject_GetIter(source);
    out=streaming?PySet_New(NULL):(compact?PyDict_New():PyList_New(0));
    if(streaming) {
        added=PyUnicode_FromString("added");modified=PyUnicode_FromString("modified");removed=PyUnicode_FromString("removed");
        if(!added || !modified || !removed) goto fail;
    }
    if(!iterator || !out) goto fail;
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
        if(size!=width) {bad(table,count+1,"Column count differs from header");goto fail;}
        PyObject *fields[10]={NULL};
        unsigned long long amount=0;
        for(int i=0;i<s->n;i++) {
            PyObject *v=PyList_GET_ITEM(row,indices[i]);
            fields[i]=v;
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
        key=identity(s,fields);
        if(!key) goto fail;
        if(streaming) {
            PyObject *old=PyDict_GetItemWithError(prior,key);
            if(!old) {
                if(PyErr_Occurred()) goto fail;
                // Unmatched additions alone need a separate uniqueness set.
                Py_ssize_t size=PySet_GET_SIZE(out);
                if(PySet_Add(out,key)<0) goto fail;
                if(PySet_GET_SIZE(out)!=size+1) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
                if(emit(findings,table,added,key)<0) goto fail;
            } else {
                if(!PyList_CheckExact(old) || PyList_GET_SIZE(old)!=s->n-s->nk+1) {
                    PyErr_SetString(PyExc_ValueError,"Invalid prior payload");goto fail;
                }
                int marker=s->n-s->nk;
                if(PyList_GET_ITEM(old,marker)!=Py_False) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
                if(PyList_SetItem(old,marker,Py_NewRef(Py_True))<0) goto fail;
                int j=0, same=1;
                for(int i=0;i<s->n;i++) {
                    int is_key=0;
                    for(int k=0;k<s->nk;k++) if(i==s->keys[k]) is_key=1;
                    if(is_key) continue;
                    PyObject *previous=PyList_GET_ITEM(old,j++);
                    if(i==s->money) {
                        unsigned long long v=PyLong_AsUnsignedLongLong(previous);
                        if(PyErr_Occurred()) goto fail;
                        if(v!=amount) {same=0;break;}
                    } else {
                        int eq=PyObject_RichCompareBool(previous,fields[i],Py_EQ);
                        if(eq<0) goto fail;
                        if(!eq) {same=0;break;}
                    }
                }
                if(!same && emit(findings,table,modified,key)<0) goto fail;
            }
            if(summarize) {
                total_lo+=(uint64_t)amount;
                if(total_lo<(uint64_t)amount) total_hi++;
            }
            count++;Py_CLEAR(row);Py_CLEAR(key);continue;
        }
        money=PyLong_FromUnsignedLongLong(amount);
        if(!money) goto fail;
        if(compact) {
            item=payload(s,fields,money);
            if(!item) goto fail;
            PyObject *entry=PyDict_SetDefault(out,key,item);
            if(!entry) goto fail;
            if(entry!=item) {bad(table,count+1,"repeated identifier within supplier and branch");goto fail;}
        } else {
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
        Py_CLEAR(row);Py_CLEAR(key);Py_CLEAR(money);Py_CLEAR(item);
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
        Py_ssize_t pos=0;PyObject *k,*value;
        while(PyDict_Next(prior,&pos,&k,&value)) {
            int marker=s->n-s->nk;
            if(!PyList_CheckExact(value) || PyList_GET_SIZE(value)!=marker+1) {
                PyErr_SetString(PyExc_ValueError,"Invalid prior payload");goto fail;
            }
            if(PyList_GET_ITEM(value,marker)==Py_False && emit(findings,table,removed,k)<0) goto fail;
        }
        Py_CLEAR(out);
        out=summarize?Py_BuildValue("(nKK)",count,(unsigned long long)total_hi,(unsigned long long)total_lo):PyLong_FromSsize_t(count);
        if(!out) goto fail;
    }
    goto cleanup;
fail:
    Py_CLEAR(out);
cleanup:
    Py_XDECREF(row);Py_XDECREF(key);Py_XDECREF(money);Py_XDECREF(item);Py_XDECREF(source_value);
    Py_XDECREF(added);Py_XDECREF(modified);Py_XDECREF(removed);
    Py_XDECREF(iterator);Py_XDECREF(ids);Py_XDECREF(template);Py_XDECREF(amount_key);Py_XDECREF(source_key);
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
    {"records",records,METH_VARARGS,"Validate CSV rows into evidence or compact key maps"},
    {"indexed_diff",indexed_diff,METH_VARARGS,"Compare validated key maps"},
    {"table_differences",table_differences,METH_VARARGS,"Match rows while preserving complete evidence"},
    {NULL,NULL,0,NULL}
};
static struct PyModuleDef module={PyModuleDef_HEAD_INIT,"_native","Optional strict RebateCheck accelerator",-1,methods};
PyMODINIT_FUNC PyInit__native(void) {if(PyType_Ready(&TokenType)<0) return NULL; return PyModule_Create(&module);}
