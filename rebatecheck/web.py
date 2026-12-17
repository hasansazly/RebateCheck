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

from . import inputs
from .engine import reconcile, policy_rules
from .reports import esc, export, page, review

TITLE = {"claims":"Submitted claims","responses":"Supplier responses","postings":"Posted credits"}
HELP = {"claims":"Claim lines and requested amounts.",
        "responses":"Issued credits, holds and rejections.",
        "postings":"Credit memo entries in your ledger."}
MAX_BODY = 3*inputs.MAX_FILE + 3*inputs.MAX_CONFIG + 32768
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
<small>{HELP[key]}</small><input name="{key}" type="file" accept=".csv,text/csv" required></label>"""
                    for i,(key,name) in enumerate(TITLE.items(),1))
    return page("New comparison",f"""
<div class="eyebrow">01 &nbsp; / &nbsp; Select a batch</div><h1>Follow each credit.</h1>
<p class="lead">Match claims to supplier responses, then check which credits reached the ledger. Your files stay on this computer.</p>
{warning(error)}<form method="post" enctype="multipart/form-data" action="/upload">{hidden(version)}
<div class="uploads">{uploads}</div>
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
<div class="row"><small>One settled USD period · UTF-8 CSV · Up to 5 MiB and 25,000 rows per file</small>
<button>Check columns →</button></div></form>
<div class="box row"><div><h2>Try the sample</h2><p>See a short credit, a hold and a missing posting.</p></div>
{button("demo",version,"Run demo")}</div>
<details class="audit"><summary>Which columns do I need?</summary>
<p>Column names can differ. Keep IDs as text. The reason and memo columns must be present even when blank.</p>
{''.join(f'<p><b>{TITLE[k]}</b><br>{", ".join(v)}</p>' for k,v in inputs.FIELDS.items())}</details>""")


def map_form(state,error=""):
    boxes=[]
    for table,fields in inputs.FIELDS.items():
        controls=[]
        for key in fields:
            selected=state.mapping[table].get(key)
            choices='<option value="">Choose column</option>'
            for name in state.heads[table]:
                active=" selected" if name==selected else ""
                choices+=f'<option value="{esc(name)}"{active}>{esc(name)}</option>'
            controls.append(f'<label>{esc(key.replace("_"," ").capitalize())}'
                            f'<select required name="{table}.{key}">{choices}</select></label>')
        boxes.append(f'<fieldset><legend>{TITLE[table]}</legend><div class="fields">{"".join(controls)}</div></fieldset>')
    return page("Confirm columns",f"""
<div class="eyebrow">02 &nbsp; / &nbsp; Match the fields</div><h1>Confirm columns</h1>
<p class="lead">Choose each source column once. Extra columns will be ignored. Verify that identifiers retain their leading zeroes.</p>
{warning(error)}<form method="post" action="/review">{hidden(state.version)}{''.join(boxes)}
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


class Session:
    def __init__(self):
        self.clear()

    def clear(self):
        self.version=secrets.token_hex(16)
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
            self.mapping={t:{k:fields.get(t+"."+k,"") for k in cols}
                          for t,cols in inputs.FIELDS.items()}
            try:
                self.report=reconcile(inputs.parse(self.raw, self.mapping, controls=self.controls),self.policy)
            except ValueError as exc:
                return 422,map_form(self,str(exc))
            self.raw=self.heads=None
            self.version=secrets.token_hex(16)
            return 200,result(self)
        self.clear()
        try:
            if path=="/demo":
                self.report=reconcile(inputs.parse(inputs.read_files(Path(__file__).with_name("sample"))))
                self.mapping=self.report["mapping"]
                return 200,result(self)
            if path!="/upload":
                raise ValueError("Start a comparison before mapping")
            self.raw={t:fields[t] for t in TITLE if t in fields}
            self.heads=inputs.headers(self.raw)
            self.policy=inputs.config(fields["policy"]) if fields.get("policy") else {}
            policy_rules(self.policy)
            if "controls" in fields:
                self.controls = inputs.config(fields["controls"])
            self.mapping=inputs.default_mapping(self.heads)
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
            raise ValueError("Expected a three-file upload")
        header=("Content-Type: "+content_type+"\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii")
        msg=BytesParser(policy=policy.default).parsebytes(header+body)
        if msg.defects or not msg.is_multipart():
            raise ValueError("Malformed upload")
        for entry in msg.iter_parts():
            name=entry.get_param("name",header="content-disposition")
            if (name not in (*TITLE,"policy","mapping","controls","version") or name in parts or
                entry.defects or entry.is_multipart() or entry.get("Content-Transfer-Encoding")):
                raise ValueError("Unexpected or repeated form field")
            value=entry.get_payload(decode=True)
            # Browsers submit an unselected file input with an empty filename.
            if name == "controls" and not value and entry.get_filename() == "":
                value = None
            parts[name]=value.decode("ascii") if name=="version" else value
        if parts.get("controls") is None:
            parts.pop("controls", None)
    else:
        if content_type.split(";")[0]!="application/x-www-form-urlencoded":
            raise ValueError("Expected form data")
        pairs=parse_qsl(body.decode(),keep_blank_values=True,strict_parsing=True,max_num_fields=40,errors="strict")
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
        if self.path not in ("/upload","/demo","/review","/reset"):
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
