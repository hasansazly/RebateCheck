import hashlib
from copy import deepcopy
from pathlib import Path
import unittest
from benchmarks import protocol as p


class Study(unittest.TestCase):
    def test_reproducible(self):
        self.assertEqual(list(p.cases('first',7)), list(p.cases('first',7)))
        self.assertNotEqual(list(p.cases('next',7)), list(p.cases('first',7)))

    def test_scores(self):
        a={0:{('a',),('b',)},1:set()}
        b={0:{('b',)},1:{('c',)}}
        s=p.score(a,b)
        self.assertEqual([s[k] for k in ('tp','fp','fn','precision','recall','f1')],[1,1,1,.5,.5,.5])
        self.assertEqual(p.score({0:set()},{0:set()})['f1'],1)
        for bad in [{0:set()},{0:set(),1:set(),2:set()},{0:[],1:set()}]:
            with self.assertRaises(ValueError):
                p.score(a,bad)

    def test_manual(self):
        data={'claims':[['S','A','C','01','X','9.00']],
              'responses':[['S','A','C','01','X','R','ISSUED','M','8.00','']],
              'postings':[['S','A','M','P','7.00']]}
        want={('claim','S','A','C','01'),('memo','S','A','M')}
        for mode in p.MODES:
            self.assertEqual(p.reference(deepcopy(data),mode),want)

    def test_alerts_and_controls(self):
        example=list(p.cases(p.DEV,40))
        self.assertEqual(sum(not truth for _,truth in example),8)
        self.assertTrue(all(p.reference(d,'configured')==truth for d,truth in example))
        self.assertTrue(any(p.reference(d,'all_notes')!=truth for d,truth in example))
        self.assertTrue(any(p.reference(d,'ignore_notes')!=truth for d,truth in example))

    def test_locked(self):
        root=Path(__file__).resolve().parents[1]
        for row in (root/'benchmarks/protocol.sha256').read_text().splitlines():
            sha,name=row.split('  ',1)
            self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),sha)
