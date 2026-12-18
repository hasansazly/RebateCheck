"""Ephemeral local form-based interface with no third-party assets."""
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import secrets
from threading import Lock
from urllib.parse import parse_qsl
import webbrowser

from . import inputs, accounting
from .engine import reconcile, policy_rules
from .reports import esc, export, page, review

TITLE = {"claims":"Submitted claims","responses":"Supplier responses","postings":"Posted credits"}
HELP = {"claims":"Claim lines and requested amounts.",
        "responses":"Issued credits, holds and rejections.",
        "postings":"Credit memo entries in your ledger."}
REFERENCE = tuple("ref_" + key for key in TITLE)
MAX_BODY = 6*inputs.MAX_FILE + 3*inputs.MAX_CONFIG + 32768
PAGE_SIZE = 50


def hidden(version):
    return f'<input type="hidden" name="version" value="{version}">'


def button(path,version,text):
    return (f'<form method="post" action="/{path}">{hidden(version)}'
            f'<button class="secondary">{text}</button></form>')


def warning(error):
    return f'<div class="error" role="alert">{esc(error)}</div>' if error else ""


def start(version,error=""):
    uploads="".join(f"""<label><small class="eyebrow">File 0{i}</small>{name}
<small>{HELP[key]}</small><input name="{key}" type="file" accept=".csv,.tsv,.xlsx,text/csv" required></label>"""
                    for i,(key,name) in enumerate(TITLE.items(),1))
    reference = "".join(f'<label>{name}<input name="ref_{key}" type="file" accept=".csv,.tsv,.xlsx,text/csv"></label>'
                        for key, name in TITLE.items())
    return page("New comparison",f"""
<div class="eyebrow">01 &nbsp; / &nbsp; Select a batch</div><h1>Follow each credit.</h1>
<p class="lead">Match claims to supplier responses, then check which credits reached the ledger. Your files stay on this computer.</p>
{warning(error)}<form method="post" enctype="multipart/form-data" action="/upload">{hidden(version)}
<label class="box">Import format<select name="accounting">
<option value="no">Standard CSV · strict</option>
<option value="yes">Accounting exports · CSV, TSV or Excel (.xlsx)</option></select>
<small>Accounting mode suggests columns. Use one flat sheet per role, text IDs and positive USD. Formulas are unsupported.</small></label>
<div class="uploads">{uploads}</div>
<details class="box"><summary>Compare with an earlier export</summary>
<p>Choose all three files from a trusted copy of the same period. We’ll show changes even when
totals still match. Use stable IDs and verify any approved corrections.</p>
<div class="uploads">{reference}</div></details>
<details class="box"><summary>Optional mapping, approved notes and control totals</summary>
<p>Use a saved mapping to match columns. Only include notes a reviewer has approved for an exact supplier. An approved note cannot clear a dollar difference.</p>
<label>Column mapping JSON<input name="mapping" type="file" accept=".json"></label><br>
<label>Approved notes JSON<input name="policy" type="file" accept=".json"></label>
<p>To catch incomplete exports, enter row counts and USD totals from a separate source report.
Use one entry per file, including held and rejected rows. Counts and totals must match exactly.</p>
<pre>{{"claims": {{"rows": 5, "usd": "3300.00"}},
 "responses": {{"rows": 5, "usd": "2350.00"}},
 "postings": {{"rows": 3, "usd": "2150.00"}}}}</pre>
<label>Independent controls JSON<input name="controls" type="file" accept=".json"></label></details>
<div class="row"><small>One settled USD period · Up to 5 MiB and 25,000 rows per file</small>
<button>Check columns →</button></div></form>
<div class="box row"><div><h2>Try the sample</h2><p>See a short credit, a hold and a missing posting.</p></div>
{button("demo",version,"Run demo")}</div>
<div class="box row"><div><h2>Can you spot the shifted cent?</h2>
<p>Two postings changed. The $100 total still matches.</p></div>
{button("cent",version,"Run one-cent demo")}</div>
<details class="audit"><summary>Which columns do I need?</summary>
<p>Column names can differ. Keep IDs as text. The reason and memo columns must be present even when blank.</p>
{''.join(f'<p><b>{TITLE[k]}</b><br>{", ".join(v)}</p>' for k,v in inputs.FIELDS.items())}</details>""")


def mapping_boxes(heads, mapping, prefix="", title=""):
    boxes=[]
    for table,fields in inputs.FIELDS.items():
        controls=[]
        for key in fields:
            selected=mapping[table].get(key)
            choices='<option value="">Choose column</option>'
            for name in heads[table]:
                active=" selected" if name==selected else ""
                choices+=f'<option value="{esc(name)}"{active}>{esc(name)}</option>'
            controls.append(f'<label>{esc(key.replace("_"," ").capitalize())}'
                            f'<select required name="{prefix}{table}.{key}">{choices}</select></label>')
        unused = [esc(h) for h in heads[table] if h not in mapping[table].values()]
        note = ("<small>Outside the initial mapping · " + " · ".join(unused) + "</small>") if unused else ""
        boxes.append(f'<fieldset><legend>{title}{TITLE[table]}</legend><div class="fields">{"".join(controls)}</div>{note}</fieldset>')
    return boxes


def map_form(state,error=""):
    boxes = mapping_boxes(state.heads, state.mapping)
    if state.ref_raw is not None:
        boxes.extend(mapping_boxes(state.ref_heads, state.ref_mapping, "ref_", "Earlier export · "))
    confirm = ""
    if state.accounting:
        confirm = """<div class="notice">Review all suggested fields and unused columns. Check both exports when comparing.
<label><input type="checkbox" style="display:inline;width:auto" name="confirm" value="yes" required>
I checked the mappings, text IDs, period and USD amounts.</label></div>"""
    return page("Confirm columns",f"""
<div class="eyebrow">02 &nbsp; / &nbsp; Match the fields</div><h1>Confirm columns</h1>
<p class="lead">Choose each source column once. Accounting mode also checks recognized currency columns. Verify that identifiers retain their leading zeroes.</p>
{warning(error)}<form method="post" action="/review">{hidden(state.version)}{''.join(boxes)}{confirm}
<label>Review order<select name="order"><option value="original">By stage and ID</option>
<option value="largest">Largest absolute difference first</option></select></label>
<div class="row"><small>{len(state.policy)} suppliers with a note policy{" · Control totals required" if state.controls is not None else ""}</small><button>Compare records →</button></div></form>
<div class="actions">{button("reset",state.version,"Discard batch")}</div>""")


def result(state,number=1):
    rows=state.report["exceptions"]
    pages=max(1,(len(rows)+PAGE_SIZE-1)//PAGE_SIZE)
    if number<1 or number>pages:
        raise ValueError("Page unavailable")
    links="".join(f'<a class="button" href="/download/{state.version}/{name}">{label}</a>' for name,label in
                  [("review.csv","Review CSV"),("review.html","Offline report"),("review.json","JSON"),("mapping.json","Save mapping")])
    nav=""
    if pages>1:
        nav=f"<small>Page {number} of {pages} · Exports include all rows</small>"
        for n,text in ((number-1,"Previous"),(number+1,"Next")):
            if 1<=n<=pages:
                nav+=f'<a href="/page/{state.version}/{n}">{text}</a>'
    actions=f'<div class="actions">{links}{button("reset",state.version,"Discard batch")}</div><div class="actions">{nav}</div>'
    return page("Review",review(state.report,actions,rows[(number-1)*PAGE_SIZE:number*PAGE_SIZE]))


def cent_demo():
    """Small fictional revisions. All three independent controls agree."""
    claims = b"supplier,branch,claim,line,sku,requested_usd\nA,NE,001,01,LED,100.00\n"
    replies = (b"supplier,branch,claim,line,sku,event,status,memo,issued_usd,reason\n"
               b"A,NE,001,01,LED,E1,ISSUED,M1,100.00,\n")
    head = b"supplier,branch,memo,posting,posted_usd\n"
    prior = head + b"A,NE,M1,P1,75.00\nA,NE,M1,P2,25.00\n"
    now = head + b"A,NE,M1,P2,25.01\nA,NE,M1,P1,74.99\n"
    expected = {t: {"rows": 2 if t == "postings" else 1, "usd": "100.00"} for t in TITLE}
    files = dict(claims=claims, responses=replies)
    return reconcile(inputs.parse(dict(files, postings=now), controls=expected),
                     reference=inputs.parse(dict(files, postings=prior)))


def selection(fields, prefix=""):
    return {t: {k: fields.get(prefix+t+"."+k,"") for k in cols} for t,cols in inputs.FIELDS.items()}


class Session:
    def __init__(self):
        self.clear()

    def clear(self):
        self.version=secrets.token_hex(16)
        self.accounting = False
        self.ref_raw=self.ref_heads=self.ref_mapping=None
        self.raw=self.heads=self.report=self.mapping=self.policy=self.controls=None

    def view(self):
        if self.report is not None:
            return result(self)
        if self.raw is not None:
            return map_form(self)
        return start(self.version)

    def change(self,path,fields):
        if fields.pop("version",None)!=self.version:
            return 409,page("Expired",'<h1>Review changed</h1><a href="/">Open current batch</a>')
        if path=="/reset":
            self.clear()
            return 200,start(self.version)
        if path=="/review" and self.raw is not None:
            load = accounting.load if self.accounting else inputs.parse
            self.mapping = selection(fields)
            if self.ref_raw is not None:
                self.ref_mapping = selection(fields, "ref_")
            if self.accounting and fields.get("confirm") != "yes":
                return 422, map_form(self, "Confirm the accounting export fields before comparison")
            reference = None
            if self.ref_raw is not None:
                try:
                    reference = load(self.ref_raw, self.ref_mapping)
                except ValueError as exc:
                    return 422, map_form(self, f"Earlier export — {exc}")
            try:
                current = load(self.raw, self.mapping, controls=self.controls)
                self.report = reconcile(current, self.policy, reference=reference)
                if fields.get("order") == "largest":
                    accounting.prioritize(self.report)
            except ValueError as exc:
                return 422,map_form(self,str(exc))
            self.raw=self.heads=self.ref_raw=self.ref_heads=None
            self.version=secrets.token_hex(16)
            return 200,result(self)
        self.clear()
        try:
            if path == "/cent":
                self.report = cent_demo()
                self.mapping = self.report["mapping"]
                return 200,result(self)
            if path=="/demo":
                self.report=reconcile(inputs.parse(inputs.read_files(Path(__file__).with_name("sample"))))
                self.mapping=self.report["mapping"]
                return 200,result(self)
            if path!="/upload":
                raise ValueError("Start a comparison before mapping")
            if fields.get("accounting", b"no") not in (b"yes", b"no"):
                raise ValueError("Choose a supported import format")
            self.accounting = fields.get("accounting") == b"yes"
            headers = accounting.headers if self.accounting else inputs.headers
            suggest = accounting.suggest if self.accounting else inputs.default_mapping
            self.raw={t:fields[t] for t in TITLE if t in fields}
            self.heads=headers(self.raw)
            if any(name in fields for name in REFERENCE):
                if not all(fields.get(name) for name in REFERENCE):
                    raise ValueError("Choose all three earlier files or leave all three empty")
                self.ref_raw = {t: fields["ref_"+t] for t in TITLE}
                try:
                    self.ref_heads = headers(self.ref_raw)
                except ValueError as exc:
                    raise ValueError(f"Earlier export — {exc}") from exc
                self.ref_mapping = suggest(self.ref_heads)
            self.policy=inputs.config(fields["policy"]) if fields.get("policy") else {}
            policy_rules(self.policy)
            if "controls" in fields:
                self.controls = inputs.config(fields["controls"])
            self.mapping=suggest(self.heads)
            if fields.get("mapping"):
                mapping=inputs.config(fields["mapping"])
                if set(mapping)!=set(TITLE):
                    raise ValueError("Mapping must name all three inputs")
                for k in TITLE:
                    inputs.positions(k,self.heads[k],mapping[k])
                self.mapping=mapping
            return 200,map_form(self)
        except ValueError as exc:
            self.clear()
            return 422,start(self.version,str(exc))


def form_fields(body,content_type,upload):
    parts={}
    if upload:
        if not content_type.lower().startswith("multipart/form-data;") or len(content_type)>300:
            raise ValueError("Expected CSV file uploads")
        header=("Content-Type: "+content_type+"\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii")
        msg=BytesParser(policy=policy.default).parsebytes(header+body)
        if msg.defects or not msg.is_multipart():
            raise ValueError("Malformed upload")
        for entry in msg.iter_parts():
            name=entry.get_param("name",header="content-disposition")
            if (name not in (*TITLE,*REFERENCE,"accounting","policy","mapping","controls","version") or name in parts or
                entry.defects or entry.is_multipart() or entry.get("Content-Transfer-Encoding")):
                raise ValueError("Unexpected or repeated form field")
            value=entry.get_payload(decode=True)
            # Browsers submit an unselected file input with an empty filename.
            if name in ("controls", *REFERENCE) and not value and entry.get_filename() == "":
                value = None
            parts[name]=value.decode("ascii") if name=="version" else value
        for name in ("controls", *REFERENCE):
            if parts.get(name) is None:
                parts.pop(name, None)
    else:
        if content_type.split(";")[0]!="application/x-www-form-urlencoded":
            raise ValueError("Expected form data")
        pairs=parse_qsl(body.decode(),keep_blank_values=True,strict_parsing=True,max_num_fields=50,errors="strict")
        parts=dict(pairs)
        if len(parts)!=len(pairs):
            raise ValueError("Repeated form field")
    return parts


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(12)

    def send(self,code,content,mime="text/html; charset=utf-8",filename=None,login=False):
        data=content.encode() if isinstance(content,str) else content
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","same-origin")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if login:
            self.send_header("Set-Cookie",self.server.cookie+"; HttpOnly; SameSite=Strict; Path=/")
            self.send_header("Location","/")
        if filename:
            self.send_header("Content-Disposition",'attachment; filename="'+filename+'"')
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return (self.headers.get("Host")==self.server.host and
                self.headers.get("Origin","http://"+self.server.host)=="http://"+self.server.host and
                self.server.cookie in self.headers.get("Cookie","").split("; "))

    def do_GET(self):
        if self.headers.get("Host")==self.server.host and self.path=="/?key="+self.server.token:
            return self.send(303,"",login=True)
        if not self.allowed():
            return self.send(403,"Open the private launch URL printed in Terminal.")
        with self.server.guard:
            state=self.server.state
            if self.path=="/":
                return self.send(200,state.view())
            parts=self.path.split("/")
            if len(parts)==4 and parts[2]==state.version and state.report is not None:
                name=parts[3]
                if parts[1]=="page" and name.isdigit() and len(name)<=5:
                    try:
                        return self.send(200,result(state,int(name)))
                    except ValueError:
                        pass
                if parts[1]=="download":
                    if name=="mapping.json":
                        return self.send(200,json.dumps(state.mapping,indent=2),"application/json",name)
                    if name in ("review.csv","review.html","review.json"):
                        ext=name.split(".")[-1]
                        mime={"html":"text/html","csv":"text/csv","json":"application/json"}[ext]
                        return self.send(200,export(state.report,ext),mime+"; charset=utf-8",name)
            self.send(404,"No report available.")

    def do_POST(self):
        if not self.allowed():
            return self.send(403,"Session unavailable")
        if self.path not in ("/upload","/demo","/cent","/review","/reset"):
            return self.send(404,"Unknown action")
        with self.server.guard:
            try:
                sizes=self.headers.get_all("Content-Length",[])
                if len(sizes)!=1 or not sizes[0].isdigit() or self.headers.get("Transfer-Encoding"):
                    raise ValueError("Provide a known request size")
                size=int(sizes[0])
                limit=MAX_BODY if self.path=="/upload" else inputs.MAX_CONFIG
                if size>limit:
                    self.server.state.clear()
                    return self.send(413,start(self.server.state.version,"Upload is too large"))
                body=self.rfile.read(size)
                if len(body)!=size:
                    raise ValueError("Incomplete upload")
                fields=form_fields(body,self.headers.get("Content-Type",""),self.path=="/upload")
                code,content=self.server.state.change(self.path,fields)
            except (ValueError,LookupError,RecursionError):
                self.server.state.clear()
                code,content=400,start(self.server.state.version,"Invalid form. Choose the files again.")
            self.send(code,content)


def make_server():
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    server.host="127.0.0.1:"+str(server.server_port)
    server.token=secrets.token_urlsafe(24)
    server.cookie="rebatecheck_"+str(server.server_port)+"="+secrets.token_hex(24)
    server.guard=Lock()
    server.state=Session()
    return server


def serve(open_browser=True):
    with make_server() as server:
        url="http://"+server.host+"/?key="+server.token
        print("Open this private local session in your browser",url,sep="\n",flush=True)
        print("Press Ctrl+C to close the session and discard the batch.",flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
