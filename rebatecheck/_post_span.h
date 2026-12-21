/* Development-only projected span probe for posting records.
 * The caller owns the immutable, UTF-8-checked blob and supplies a validated
 * projection. Refusal consumes nothing: rerun the authoritative parser from
 * the initial offset, preserving CSV/field-limit/error precedence.
 */
typedef struct { const char *text; int size, quotes; } PostCell;
typedef struct {
    PostCell cells[10];
    unsigned long long cents;
    Py_ssize_t next;
} PostSpan;

/* UTF-8 scalar walk without materialization. Decline out-of-range text,
 * boundary whitespace, C0/C1 and surrogate code points, as text_ok does. */
static int post_text(const char *s, Py_ssize_t n, int quotes) {
    if(!n || n-quotes>4096) return 0;
    Py_ssize_t p=0, logical=0;
    while(p<n) {
        unsigned char first=(unsigned char)s[p++];
        if(quotes && first=='"') p++;  // Scanner verified each pair.
        Py_UCS4 ch=first;
        if(first>=128) {
            int count;
            Py_UCS4 min;
            if(first>=194 && first<=223) {count=1;ch=first&31u;min=128;}
            else if(first>=224 && first<=239) {count=2;ch=first&15u;min=2048;}
            else if(first>=240 && first<=244) {count=3;ch=first&7u;min=65536;}
            else return 0;
            if(n-p<count) return 0;
            for(int j=0;j<count;j++) {
                unsigned char next=(unsigned char)s[p++];
                if((next&192u)!=128u) return 0;
                ch=(ch<<6)|(next&63u);
            }
            if(ch<min || ch>0x10ffff || (ch>=0xd800 && ch<=0xdfff)) return 0;
        }
        if(ch<32 || (ch>=127 && ch<=159) || ++logical>1024) return 0;
        if((logical==1 || p==n) && Py_UNICODE_ISSPACE(ch)) return 0;
    }
    return 1;
}

static int post_span(const char *s, Py_ssize_t n, Py_ssize_t start,
                     Py_ssize_t limit, int width, const int *projection, int money, PostSpan *out) {
    PostSpan row={0};
    Py_ssize_t p=start;
    if(p>=n || s[p]=='\r' || s[p]=='\n') return 0;
    for(int col=0;col<width;col++) {
        int quoted=p<n && s[p]=='"', escaped=0;
        Py_ssize_t begin=p+quoted, end;
        p=begin;
        if(quoted) {
            while(1) {
                while(p<n && s[p]!='"') p++;
                if(p==n) return 0;
                if(p+1<n && s[p+1]=='"') {escaped++;p+=2;continue;}
                end=p++;
                if(p<n && s[p]!=',' && s[p]!='\r' && s[p]!='\n') return 0;
                break;
            }
        } else {
            while(p<n && s[p]!=',' && s[p]!='\r' && s[p]!='\n') p++;
            end=p;
        }
        Py_ssize_t len=end-begin;
        if(len>limit) return 0;
        int i=projection[col];
        if(i==money) {
            if(!raw_amount_cents((const unsigned char*)s+begin,len,&row.cents) ||
               (money!=8 && !row.cents)) return 0;
        } else if(i>=0) {
            if(!(money==8 && (i==7 || i==9) && !len) && !post_text(s+begin,len,escaped)) return 0;
            row.cells[i]=(PostCell){s+begin,(int)len,escaped};
        }
        if(col+1<width) {
            if(p>=n || s[p++]!=',') return 0;
        } else if(p<n && s[p]!= '\r' && s[p]!='\n') return 0;
    }
    if(money==8) {
        PostCell status=row.cells[6];
        if(status.size==6 && !memcmp(status.text,"ISSUED",6)) {
            if(!row.cells[7].size || !row.cents) return 0;
        } else if((status.size==4 && !memcmp(status.text,"HOLD",4)) ||
                  (status.size==8 && !memcmp(status.text,"REJECTED",8))) {
            if(row.cells[7].size || row.cents || !row.cells[9].size) return 0;
        } else return 0;
    }
    if(p<n && s[p++]=='\r' && p<n && s[p]=='\n') p++;
    row.next=p;
    *out=row;  /* The only mutation is publishing a fully accepted row. */
    return 1;
}

static unsigned char post_byte(PostCell c, int *i) {
    unsigned char ch=(unsigned char)c.text[(*i)++];
    if(c.quotes && ch=='"') (*i)++;
    return ch;
}

static PyObject *post_unicode(PostCell c) {
    if(!c.quotes) return PyUnicode_DecodeUTF8(c.text,c.size,"strict");
    char buf[4096];
    int out=0;
    for(int i=0;i<c.size;) buf[out++]=(char)post_byte(c,&i);
    return PyUnicode_DecodeUTF8(buf,out,"strict");
}

/* Tooling only: serialize the accepted prefix AFTER each successful scan.
 * A future fast matcher would consume the spans directly while the blob
 * remains alive. Returned tuples here are just an audit interface.
 */
static PyObject *post_span_probe(PyObject *self, PyObject *args) {
    PyObject *blob,*map;
    Py_ssize_t start,limit;
    int width;
    if(!PyArg_ParseTuple(args,"O!nniO!",&PyBytes_Type,&blob,&start,&limit,&width,
                        &PyTuple_Type,&map)) return NULL;
    Py_ssize_t n=PyBytes_GET_SIZE(blob);
    if(start<0 || start>n || limit<1 || width<5 || width>80 ||
       PyTuple_GET_SIZE(map)!=5) goto invalid;
    int projection[80];
    for(int j=0;j<width;j++) projection[j]=-1;
    for(int i=0;i<5;i++) {
        Py_ssize_t col=PyLong_AsSsize_t(PyTuple_GET_ITEM(map,i));
        if(PyErr_Occurred()) return NULL;
        if(col<0 || col>=width || projection[col]>=0) goto invalid;
        projection[col]=i;
    }
    const char *s=PyBytes_AS_STRING(blob);
    PyObject *rows=PyList_New(0);
    if(!rows) return NULL;
    PostSpan row;
    while(post_span(s,n,start,limit,width,projection,4,&row)) {
        PyObject *record=PyTuple_New(5);
        if(!record) {Py_DECREF(rows);return NULL;}
        for(int i=0;i<5;i++) {
            PyObject *v=i<4?post_unicode(row.cells[i]):PyLong_FromUnsignedLongLong(row.cents);
            if(!v) {Py_DECREF(rows);Py_DECREF(record);return NULL;}
            PyTuple_SET_ITEM(record,i,v);
        }
        if(!record || PyList_Append(rows,record)<0) {
            Py_XDECREF(record);Py_DECREF(rows);return NULL;
        }
        Py_DECREF(record);
        start=row.next;
    }
    return Py_BuildValue("(nN)",start,rows);
invalid:
    PyErr_SetString(PyExc_ValueError,"Invalid span probe configuration");
    return NULL;
}
