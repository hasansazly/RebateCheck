from html.parser import HTMLParser
from http.client import HTTPConnection
from urllib.parse import urlencode
import threading
import unittest

from rebatecheck.inputs import FIELDS
from rebatecheck.web import make_server


class Page(HTMLParser):
    def __init__(self,data):
        super().__init__()
        self.hidden={}
        self.selected={}
        self.hrefs=[]
        self.feed(data.decode())

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='input' and a.get('type')=='hidden':
            self.hidden[a['name']]=a.get('value')
        if tag=='select':
            self.key=a['name']
        if tag=='option' and 'selected' in a:
            self.selected[self.key]=a['value']
        if tag=='a':
            self.hrefs.append(a['href'])


class LocalSession(unittest.TestCase):
    def setUp(self):
        self.server=make_server()
        thread=threading.Thread(target=self.server.serve_forever,kwargs={'poll_interval':.01},daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.cookie=''
        self.request("GET", "/?key="+self.server.token,303)
        self.home=self.request('GET','/')

    def request(self,method,path,expected=200,body=b'',headers=None):
        c=HTTPConnection(*self.server.server_address,timeout=4)
        c.request(method,path,body=body,headers={'Cookie':self.cookie,**(headers or {})})
        response=c.getresponse()
        data=response.read()
        self.headers=response.headers
        if response.getheader('Set-Cookie'):
            self.cookie=response.getheader('Set-Cookie').split(';')[0]
        c.close()
        self.assertEqual(response.status,expected,data[-320:])
        return data

    def form(self,path,page,expected=200,**kwargs):
        p=Page(page)
        body=urlencode({**p.hidden,**p.selected,**kwargs})
        return self.request('POST',path,expected,body,{'Content-Type':'application/x-www-form-urlencoded'})

    def upload(self,raw,page=None,expected=200,**extra):
        fields=Page(page or self.home).hidden
        buf=bytearray()
        for name,value in {**fields,**raw,**extra}.items():
            header=f'--rc-boundary\r\nContent-Disposition: form-data; name="{name}"'
            if isinstance(value,bytes):
                header+='; filename="file.csv"\r\nContent-Type: text/csv'
            else:
                value=value.encode()
            buf.extend((header+'\r\n\r\n').encode()+value+b'\r\n')
        buf.extend(b'--rc-boundary--\r\n')
        return self.request('POST','/upload',expected,bytes(buf),
                            {'Content-Type':'multipart/form-data; boundary=rc-boundary'})

    def download(self,page,ext):
        path=next(x for x in Page(page).hrefs if x.endswith(ext))
        return self.request('GET',path)
