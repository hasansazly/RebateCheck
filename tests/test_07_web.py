import json
from tests.webclient import LocalSession,Page
from tests.test_03_inputs import sample,base
from benchmarks.protocol import raw_files


class BrowserFlow(LocalSession):
    def test_demo(self):
        self.assertIn(b'Run demo',self.home)
        page=self.form('/demo',self.home)
        self.assertIn(b'3 items need review',page)
        self.assertIn(b'documentation requested',page)
        self.assertIn(b'CR02',page)
        self.assertEqual(len(json.loads(self.download(page,'review.json'))['exceptions']),3)
        self.assertIn(b'approved_note_events',self.download(page,'review.json'))
        self.assertIn(b'posting_not_found',self.download(page,'review.csv'))
        self.assertIn(b'Posting missing',self.download(page,'review.html'))
        self.assertIn('postings',json.loads(self.download(page,'mapping.json')))
        self.assertIn(b'Run demo',self.form('/reset',page))

    def test_renamed_and_reused(self):
        raw=sample()
        raw['claims']=raw['claims'].replace(b'claim,','Kundennummer Ω,'.encode())
        mapping=self.upload(raw)
        self.assertIn(b'Confirm columns',mapping)
        page=self.form('/review',mapping,**{'claims.claim':'Kundennummer Ω'})
        self.assertIn(b'Short credit',page)
        saved=self.download(page,'mapping.json')
        home=self.form('/reset',page)
        mapping=self.upload(raw,page=home,mapping=saved)
        self.assertEqual(Page(mapping).selected['claims.claim'],'Kundennummer Ω')
        self.assertIn(b'Short credit',self.form('/review',mapping))

    def test_clean_policy(self):
        data=base()
        data['responses'][0][-1]='routine'
        mapping=self.upload(raw_files(data),policy=b'{"S":["routine"]}')
        page=self.form('/review',mapping)
        self.assertIn(b'No differences found',page)
        self.assertEqual(json.loads(self.download(page,'review.json'))['approved_note_events'],1)

    def test_invalid_mapping(self):
        step=self.upload(sample())
        error=self.form('/review',step,422,**{'claims.claim':'line'})
        self.assertIn(b'at most once',error)
        self.assertNotIn(b'No differences found',error)
        self.assertIn(b'Short credit',self.form('/review',error,**{'claims.claim':'claim'}))

    def test_untrusted_text(self):
        data=base()
        data['responses'][0][-1]='<b>unverified</b> Ω'
        review=self.form('/review',self.upload(raw_files(data)))
        self.assertNotIn(b'<b>unverified</b>',review)
        self.assertIn('&lt;b&gt;unverified&lt;/b&gt; Ω'.encode(),review)

    def test_large_review_navigation(self):
        data=base()
        data['claims']=[['S','A','001',str(i),'Z','100'] for i in range(65)]
        data['responses']=[]
        data['postings']=[]
        page=self.form('/review',self.upload(raw_files(data)))
        self.assertEqual(page.count(b'<article>'),50)
        next_url=next(x for x in Page(page).hrefs if x.startswith('/page/'))
        second=self.request('GET',next_url)
        self.assertEqual(second.count(b'<article>'),15)
        self.assertEqual(len(json.loads(self.download(second,'review.json'))['exceptions']),65)
        self.form('/reset',second)
        self.request('GET',next_url,404)
