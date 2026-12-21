/* Disposable experiment, only for validated no-control posting tables.
 * Blob ownership is via the Capsule's dedicated reference. All speculative
 * scans leave the TokenReader unchanged. Refusal discards every tentative
 * finding and the caller starts the original path at its untouched cursor.
 */
#define PM_ROWS 25000u
#define PM_SLOTS 65536u
#define PM_LIMIT 64u
#define PM_CAP "rebatecheck.posting_spans"
typedef struct {
    uint64_t hash, cents;
    unsigned char seen;
    PostCell cells[];
} PostEntry;
typedef struct {
    char *rows;
    uint32_t *slots;
    uint32_t count, capacity;
    int money, fields;
    size_t stride;
    PyObject *blob;
} PostMap;

static void pm_free(PostMap *m) {
    if(!m) return;
    PyMem_Free(m->rows);PyMem_Free(m->slots);
    Py_XDECREF(m->blob);PyMem_Free(m);
}
static void pm_dealloc(PyObject *ob) {pm_free(PyCapsule_GetPointer(ob,PM_CAP));}
static int pm_fields(int money) {return money==8?10:money+1;}
static unsigned pm_keys(int money) {return money==8?35u:money==5?15u:11u;}
static PostEntry *pm_row(const PostMap *m, uint32_t index) {
    return (PostEntry*)(m->rows+m->stride*index);
}
static uint64_t pm_hash(const PostSpan *row, int money) {
    /* Ordinary routing only. Full field boundaries and canonical bytes
     * checked on collisions. The bounded probe can decline. */
    uint64_t h=UINT64_C(14695981039346656037);
    for(int i=0;i<money;i++) if(pm_keys(money)&(1u<<i)) {
        PostCell c=row->cells[i];
        h=(h^(uint64_t)(c.size-c.quotes))*UINT64_C(1099511628211);
        if(!c.quotes) {
            for(int j=0;j<c.size;j++) h=(h^(unsigned char)c.text[j])*UINT64_C(1099511628211);
        } else {
            for(int j=0;j<c.size;) h=(h^post_byte(c,&j))*UINT64_C(1099511628211);
        }
    }
    return h ^ (h>>32);
}
static int pm_eq(PostCell a, PostCell b) {
    if(a.size-a.quotes!=b.size-b.quotes) return 0;
    if(a.quotes==b.quotes) return memcmp(a.text,b.text,(size_t)a.size)==0;
    for(int i=0,j=0;i<a.size;) {
        unsigned char x=post_byte(a,&i),y=post_byte(b,&j);
        if(x!=y) return 0;
    }
    return 1;
}
static int pm_slot(const PostMap *m, const PostSpan *row, uint64_t hash) {
    unsigned slot=(unsigned)hash&(PM_SLOTS-1u);
    for(unsigned i=0;i<PM_LIMIT;i++,slot=(slot+1u)&(PM_SLOTS-1u)) {
        uint32_t index=m->slots[slot];
        if(!index) return (int)slot;
        const PostEntry *x=pm_row(m,index-1u);
        if(x->hash!=hash) continue;
        int local=m->money==8?5:3;
        if(pm_eq(x->cells[local],row->cells[local]) &&
           pm_eq(x->cells[0],row->cells[0]) && pm_eq(x->cells[1],row->cells[1]) &&
           (m->money!=5 || pm_eq(x->cells[2],row->cells[2]))) return (int)slot;
    }
    return -1;
}
static int pm_layout(PyObject *source, PyObject *map, int width, int *projection, int money) {
    if(Py_TYPE(source)!=&TokenType || ((TokenReader*)source)->delegate ||
       ((TokenReader*)source)->size<131072 || (money!=4 && money!=5 && money!=8) || width<pm_fields(money) || width>80 ||
       PyTuple_GET_SIZE(map)!=pm_fields(money)) return 0;
    for(int j=0;j<width;j++) projection[j]=-1;
    for(int i=0;i<pm_fields(money);i++) {
        Py_ssize_t col=PyLong_AsSsize_t(PyTuple_GET_ITEM(map,i));
        if(col<0 || col>=width || PyErr_Occurred() || projection[col]>=0) return 0;
        projection[col]=i;
    }
    return 1;
}
static PyObject *post_index(PyObject *self,PyObject *args) {
    PyObject *source,*map;
    int width, money, projection[80];
    if(!PyArg_ParseTuple(args,"OiiO!",&source,&width,&money,&PyTuple_Type,&map)) return NULL;
    if(!pm_layout(source,map,width,projection,money)) {
        if(PyErr_Occurred()) return NULL;
        Py_RETURN_NONE;
    }
    TokenReader *r=(TokenReader*)source;
    PostMap *m=PyMem_Calloc(1,sizeof(*m));
    if(!m) return PyErr_NoMemory();
    m->money=money;
    m->fields=money==8?10:money;
    m->stride=sizeof(PostEntry)+sizeof(PostCell)*m->fields;
    m->blob=Py_NewRef(r->blob);
    m->slots=PyMem_Calloc(PM_SLOTS,sizeof(*m->slots));
    if(!m->slots) {pm_free(m);return PyErr_NoMemory();}
    for(Py_ssize_t p=r->pos;p<r->size;) {
        PostSpan row;
        if(m->count>=PM_ROWS || !post_span(r->data,r->size,p,r->limit,width,projection,money,&row)) goto decline;
        const uint64_t hash=pm_hash(&row,money);
        const int slot=pm_slot(m,&row,hash);
        if(slot<0 || m->slots[slot]) goto decline;
        if(m->count==m->capacity) {
            uint32_t capacity=m->capacity?m->capacity*2u:1024u;
            if(capacity>PM_ROWS) capacity=PM_ROWS;
            char *rows=PyMem_Realloc(m->rows,m->stride*capacity);
            if(!rows) {pm_free(m);return PyErr_NoMemory();}
            m->rows=rows;m->capacity=capacity;
        }
        PostEntry *slot_row=pm_row(m,m->count);
        slot_row->hash=hash;slot_row->cents=row.cents;slot_row->seen=0;
        memcpy(slot_row->cells,row.cells,sizeof(PostCell)*m->fields);
        m->slots[slot]=++m->count;
        p=row.next;
    }
    if(money==5 && !m->count) goto decline;
    PyObject *capsule=PyCapsule_New(m,PM_CAP,pm_dealloc);
    if(!capsule) pm_free(m);
    return capsule;
decline:
    pm_free(m);
    Py_RETURN_NONE;
}
static int pm_emit(PyObject *findings,const char *action,const PostCell *cells,int money) {
    PyObject *change=PyTuple_New(money==5?6:5);
    if(!change) return -1;
    for(int i=0,j=0;i<PyTuple_GET_SIZE(change);i++) {
        PyObject *v;
        if(i==0) v=PyUnicode_FromString(money==4?"postings":money==5?"claims":"responses");
        else if(i==1) v=PyUnicode_FromString(action);
        else {
            while(!(pm_keys(money)&(1u<<j))) j++;
            v=post_unicode(cells[j++]);
        }
        if(!v) {Py_DECREF(change);return -1;}
        PyTuple_SET_ITEM(change,i,v);
    }
    Py_ssize_t before=PySet_GET_SIZE(findings);
    int rc=PySet_Add(findings,change);
    Py_DECREF(change);
    return rc<0?-1:PySet_GET_SIZE(findings)!=before;
}
static PyObject *post_compare(PyObject *self,PyObject *args) {
    PyObject *source,*map,*capsule;
    int width, money, projection[80];
    if(!PyArg_ParseTuple(args,"OiiO!O",&source,&width,&money,&PyTuple_Type,&map,&capsule)) return NULL;
    if(!pm_layout(source,map,width,projection,money)) {
        if(PyErr_Occurred()) return NULL;
        Py_RETURN_NONE;
    }
    PostMap *m=PyCapsule_GetPointer(capsule,PM_CAP);
    if(!m) return NULL;
    if(m->money!=money) Py_RETURN_NONE;
    TokenReader *r=(TokenReader*)source;
    PyObject *found=PySet_New(NULL);
    if(!found) return NULL;
    unsigned count=0, seen=0;
    unsigned skip=pm_keys(money)|(1u<<money);
    /* Also resets if this private diagnostic calls compare twice. */
    for(uint32_t j=0;j<m->count;j++) pm_row(m,j)->seen=0;
    for(Py_ssize_t p=r->pos;p<r->size;) {
        PostSpan row;
        if(count++>=PM_ROWS || !post_span(r->data,r->size,p,r->limit,width,projection,money,&row)) goto decline;
        int slot=pm_slot(m,&row,pm_hash(&row,money));
        if(slot<0) goto decline;
        uint32_t index=m->slots[slot];
        if(!index) {
            int rc=pm_emit(found,"added",row.cells,money);
            if(rc<0) goto fail;
            if(!rc) goto decline;
        } else {
            PostEntry *old=pm_row(m,index-1u);
            if(old->seen) goto decline;
            old->seen=1;seen++;
            int same=old->cents==row.cents;
            for(int j=0;same && j<m->fields;j++)
                if(!(skip&(1u<<j))) same=pm_eq(old->cells[j],row.cells[j]);
            if(!same && pm_emit(found,"modified",row.cells,money)<0) goto fail;
        }
        p=row.next;
    }
    if(money==5 && !count) goto decline;
    if(seen<m->count)
        for(uint32_t j=0;j<m->count;j++) if(!pm_row(m,j)->seen)
            if(pm_emit(found,"removed",pm_row(m,j)->cells,money)<0) goto fail;
    return Py_BuildValue("(IN)",count,found);
decline:
    Py_DECREF(found);
    Py_RETURN_NONE;
fail:
    Py_DECREF(found);
    return NULL;
}
