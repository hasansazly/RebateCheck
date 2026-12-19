/* Local, bounded, byte-oriented CSV tokenizer. Original MIT implementation.
 * The Python caller verifies complete UTF-8 first. The default Excel dialect
 * is handled below; unusual or malformed syntax delegates at the beginning
 * of the current logical record to Python's authoritative strict reader.
 * No global cache, no borrowed raw pointers beyond the owning bytes object.
 */
#include <string.h>
#define TOKEN_CACHE 2048
static int text_ok(PyObject *v, int optional);
static int raw_amount_cents(const unsigned char *p, Py_ssize_t n, unsigned long long *result);
typedef struct {
    const char *start;
    Py_ssize_t length;
    PyObject *value;
    int escaped, valid;
} TokenEntry;
typedef struct {
    PyObject_HEAD
    PyObject *blob, *fallback, *delegate;
    const char *data;
    Py_ssize_t size, pos, limit;
    TokenEntry *cache;
    unsigned cache_size;
    int projected, width, money_col, has_valid;
    int compact, field_count, money_valid;
    unsigned long long money_amount;
    int out_index[80];
    unsigned char project[80];
    int valid[80];
} TokenReader;

static void token_dealloc(TokenReader *self) {
    if(self->cache) {
        for(unsigned i=0;i<self->cache_size;i++) Py_XDECREF(self->cache[i].value);
        PyMem_Free(self->cache);
    }
    Py_XDECREF(self->blob);
    Py_XDECREF(self->fallback);
    Py_XDECREF(self->delegate);
    Py_TYPE(self)->tp_free((PyObject*)self);
}

/* Hash only a few bytes; exact byte equality is always verified. A collision
 * costs one allocation, never changes semantics, and the cache is bounded. */
static unsigned token_slot(const char *p, Py_ssize_t n) {
    uint64_t a=0,b=0;
    if(n>=8) {
        memcpy(&a,p,8);memcpy(&b,p+n-8,8);
    } else if(n) memcpy(&a,p,(size_t)n);
    uint64_t h=(a^(b*UINT64_C(0x9e3779b97f4a7c15))^((uint64_t)n*UINT64_C(0xbf58476d1ce4e5b9)));
    h ^= h >> 30; h *= UINT64_C(0xbf58476d1ce4e5b9);h ^= h >> 27;
    return (unsigned)h;
}

static PyObject *token_value(TokenReader *self,const char *p,Py_ssize_t n,int escaped,int *valid) {
    TokenEntry *entry=NULL;
    if(n && n<=128 && self->cache) {
        entry=&self->cache[(token_slot(p,n) ^ (escaped ? 1u : 0u)) & (self->cache_size-1)];
        if(entry->value && entry->length==n && entry->escaped==escaped && memcmp(entry->start,p,(size_t)n)==0) {
            if(valid) {
                if(entry->valid<0) entry->valid=text_ok(entry->value,0);
                *valid=entry->valid;
            }
            return Py_NewRef(entry->value);
        }
    }
    PyObject *v;
    if(!escaped) v=PyUnicode_DecodeUTF8(p,n,"strict");
    else {
        // Unescape into an owned temporary byte buffer. Quote pairs were
        // checked during structural scanning; no writes to the input.
        char *buf=PyMem_Malloc((size_t)n);
        if(!buf) return PyErr_NoMemory();
        Py_ssize_t out=0;
        for(Py_ssize_t i=0;i<n;i++) {
            buf[out++]=p[i];
            if(p[i]=='"' && i+1<n && p[i+1]=='"') i++;
        }
        v=PyUnicode_DecodeUTF8(buf,out,"strict");
        PyMem_Free(buf);
    }
    if(v && valid) *valid=text_ok(v,0);
    if(v && entry) {
        Py_XDECREF(entry->value);
        entry->start=p;entry->length=n;entry->escaped=escaped;entry->valid=valid?*valid:-1;entry->value=Py_NewRef(v);
    }
    return v;
}

static PyObject *token_delegate(TokenReader *self,Py_ssize_t start) {
    // All earlier records are already complete. Starting at this byte
    // offset preserves the exact diagnostic and record precedence.
    PyObject *offset=PyLong_FromSsize_t(start);
    if(!offset) return NULL;
    PyObject *reader=PyObject_CallFunctionObjArgs(self->fallback,self->blob,offset,NULL);
    Py_DECREF(offset);
    if(!reader) return NULL;
    self->delegate=PyObject_GetIter(reader);
    Py_DECREF(reader);
    if(!self->delegate) return NULL;
    return PyIter_Next(self->delegate);
}

static PyObject *token_next(TokenReader *self) {
    self->has_valid=0;
    if(self->delegate) return PyIter_Next(self->delegate);
    Py_ssize_t start=self->pos, p=start, n=self->size;
    const char *s=self->data;
    if(p>=n) return NULL;
    int counted=self->projected && s[p]!='\r' && s[p]!='\n';
    Py_ssize_t col=0;
    PyObject *row=PyList_New(counted?(self->compact?self->field_count:self->width):0);
    if(!row) return NULL;
    if(s[p]=='\r' || s[p]=='\n') goto finish;
    while(1) {
        Py_ssize_t begin=p,end=p;
        int escaped=0;
        if(p<n && s[p]=='"') {
            begin=++p;
            while(1) {
                while(p<n && s[p]!='"') p++;
                if(p==n) goto fallback;
                if(p+1<n && s[p+1]=='"') {escaped=1;p+=2;continue;}
                end=p++;
                if(p<n && s[p]!=',' && s[p]!='\r' && s[p]!='\n') goto fallback;
                break;
            }
        } else {
            begin=p;
            while(p<n && s[p]!=',' && s[p]!='\r' && s[p]!='\n') p++;
            end=p;
        }
        // Byte length is an upper bound on decoded code points, including
        // quote escaping. Delegate potential field-limit cases to _csv.
        if(end-begin>self->limit) goto fallback;
        // Projection is enabled only after the authoritative header and
        // source mapping have been validated. Ignored cells still undergo
        // structural and field-size checks, but need no Unicode allocation.
        if(counted && col>=self->width) goto fallback;
        if(counted && self->compact && !self->project[col]) {
            // Omit unrequested values only after checking grammar and field limit.
        } else {
            PyObject *value;
            if(counted && self->compact && col==self->money_col) {
                self->money_valid=!escaped && raw_amount_cents(
                    (const unsigned char*)(s+begin),end-begin,&self->money_amount);
                value=Py_NewRef(Py_None);
            } else {
                value=(self->projected && (col>=80 || !self->project[col])) ?
                       Py_NewRef(Py_None) : token_value(self,s+begin,end-begin,escaped,
                           counted && col!=self->money_col ? &self->valid[col] : NULL);
            }
            if(!value) goto fail;
            if(counted) PyList_SET_ITEM(row,self->compact?self->out_index[col]:col,value);
            else {
                int status=PyList_Append(row,value);
                Py_DECREF(value);
                if(status<0) goto fail;
            }
        }
        col++;
        if(p>=n || s[p]!=',') break;
        p++;
    }
finish:
    if(counted && col!=self->width) goto fallback;
    if(p<n) {
        if(s[p++]=='\r' && p<n && s[p]=='\n') p++;
    }
    self->pos=p;
    self->has_valid=counted;
    return row;
fallback:
    Py_DECREF(row);
    return token_delegate(self,start);
fail:
    Py_DECREF(row);
    return NULL;
}

/* Private read-only diagnostic for allocation regression tests. */
static PyObject *token_capacity(TokenReader *reader,void *closure) {
    (void)closure;
    return PyLong_FromUnsignedLong(reader->cache_size);
}
static PyGetSetDef token_getset[]={
    {"cache_capacity",(getter)token_capacity,NULL,"Allocated token cache slots",NULL},
    {NULL}
};
static PyTypeObject TokenType={
    PyVarObject_HEAD_INIT(NULL,0)
    .tp_name="rebatecheck._native.TokenReader",
    .tp_basicsize=sizeof(TokenReader),
    .tp_flags=Py_TPFLAGS_DEFAULT,
    .tp_dealloc=(destructor)token_dealloc,
    .tp_iter=PyObject_SelfIter,
    .tp_getset=token_getset,
    .tp_iternext=(iternextfunc)token_next
};

static PyObject *tokenize(PyObject *self,PyObject *args) {
    PyObject *blob,*fallback;
    Py_ssize_t limit;
    if(!PyArg_ParseTuple(args,"O!nO",&PyBytes_Type,&blob,&limit,&fallback)) return NULL;
    if(limit<1 || !PyCallable_Check(fallback)) {
        PyErr_SetString(PyExc_ValueError,"Invalid tokenizer setup");return NULL;
    }
    TokenReader *reader=PyObject_New(TokenReader,&TokenType);
    if(!reader) return NULL;
    reader->blob=Py_NewRef(blob);reader->fallback=Py_NewRef(fallback);
    reader->delegate=NULL;reader->data=PyBytes_AS_STRING(blob);
    reader->size=PyBytes_GET_SIZE(blob);reader->pos=0;reader->limit=limit;
    reader->compact=0;reader->field_count=0;reader->money_valid=0;reader->money_amount=0;
    reader->projected=0;reader->width=0;reader->money_col=-1;reader->has_valid=0;memset(reader->project,0,sizeof(reader->project));
    /* Avoid zeroing and scanning a full 2048-slot cache for tiny files.
     * The power-of-two mask preserves exact collision-checked semantics.
     * Keep the previous maximum and large-input allocation unchanged. */
    reader->cache_size=16;
    while(reader->cache_size<TOKEN_CACHE && reader->size>(Py_ssize_t)reader->cache_size*64)
        reader->cache_size*=2;
    reader->cache=PyMem_Calloc(reader->cache_size,sizeof(TokenEntry));
    if(!reader->cache) {Py_DECREF(reader);return PyErr_NoMemory();}
    if(reader->size>=3 && memcmp(reader->data,"\xef\xbb\xbf",3)==0) reader->pos=3;
    return (PyObject*)reader;
}
