import csv
import io
import json
import re
from pathlib import Path
import subprocess
import sys
import unittest
from xml.etree import ElementTree

from tools.verify import commands
from rebatecheck.engine import reconcile
from rebatecheck.inputs import parse,read_files
from rebatecheck.reports import export
from benchmarks.run import keys

ROOT=Path(__file__).resolve().parents[1]


class Delivery(unittest.TestCase):
    def test_manual_and_failure(self):
        manual=(ROOT/'docs/PROMPTS.md').read_text(encoding='utf-8')
        found=commands(manual)
        self.assertEqual(found,sorted('tests.'+x.stem for x in (ROOT/'tests').glob('test_*.py')))
        for broken in [manual.replace("Prompt 01 verified","Prompt 99 verified"),
                       manual.replace("### Prompt 12","### Prompt 01"),
                       manual.replace("tests.test_01_original","tests.test_06_cli")]:
            with self.assertRaises(ValueError):
                commands(broken)

    def test_examples_are_current(self):
        result=reconcile(parse(read_files(ROOT/'rebatecheck/sample')))
        for kind in ('json','html','csv'):
            file=ROOT/'examples'/('review.'+kind)
            self.assertEqual(export(result,kind),file.read_bytes())
        rows=list(csv.DictReader(io.StringIO(export(result,'csv').decode())))
        self.assertEqual(len(rows),3)
        self.assertEqual(result['mapping'],json.loads((ROOT/'examples/mapping.json').read_text()))

    def test_graphic_claim(self):
        ElementTree.parse(ROOT/'docs/assets/offsets.svg')
        report=reconcile(parse(read_files(ROOT/'examples/offsets')))
        self.assertEqual(set(report['totals_usd'].values()),{'200.00'})
        self.assertEqual(keys(report),{('claim','M1','NE','002','01'),('claim','M1','NE','002','02')})
        self.assertEqual([r['left_minus_right_usd'] for r in report['exceptions']],['10.00','-10.00'])

    def test_markdown_links(self):
        for f in [ROOT/'README.md',*ROOT.glob('docs/*.md')]:
            for link in re.findall(r'\]\(([^)]+)\)',f.read_text(encoding='utf-8')):
                if link.startswith(('https://','#')):
                    continue
                target=(f.parent/link.split('#')[0]).resolve()
                self.assertTrue(target.is_relative_to(ROOT) and target.exists(),(f.name,link))

    def test_no_private_sources(self):
        files=[f.relative_to(ROOT).as_posix() for f in ROOT.rglob('*.csv')
               if not any(part.startswith('.') or part in ('dist','build','private','reports') for part in f.relative_to(ROOT).parts)]
        for f in files:
            self.assertTrue(f.startswith(('benchmarks/original/example/','examples/offsets/',
                                          'rebatecheck/sample/')) or f=='examples/review.csv',f)
        self.assertEqual(len(files),10)
        for f in ROOT.rglob('*.py'):
            if any(part.startswith('.') for part in f.relative_to(ROOT).parts):
                continue
            compile(f.read_text(encoding='utf-8'),str(f),'exec')

    def test_release_guard(self):
        from benchmarks import freeze
        with self.assertRaisesRegex(RuntimeError,"Never redraw"):
            freeze.decide()
        self.assertTrue((ROOT/'docs/BENCHMARK.md').is_file())
