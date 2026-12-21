import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]


class Package(unittest.TestCase):
    def test_repository(self):
        for path in ('README.md','LICENSE','CHANGELOG.md','CONTRIBUTING.md','SECURITY.md',
                     'docs/USAGE.md','docs/EXTERNAL.md','.github/workflows/test.yml',
                     '.github/workflows/release.yml','Launch.command','tools/browser_smoke.py'):
            with self.subTest(path=path):
                self.assertGreater((ROOT/path).stat().st_size,70)
        with (ROOT/'pyproject.toml').open('rb') as f:
            conf=tomllib.load(f)
        self.assertEqual(conf['project']['dependencies'],[])
        self.assertEqual(conf['project']['scripts']['rebatecheck'],'rebatecheck.__main__:main')
        if os.name != 'nt':
            subprocess.run(['bash','-n',ROOT/'Launch.command'],check=True)

    def test_workflows(self):
        test=(ROOT/'.github/workflows/test.yml').read_text()
        release=(ROOT/'.github/workflows/release.yml').read_text()
        self.assertIn('macos-latest',test)
        self.assertIn('ubuntu-latest',test)
        self.assertIn('tools/verify.py',test)
        self.assertIn('workflow_dispatch',release)
        self.assertNotIn('push:',release)
        for y in (test,release):
            self.assertNotIn('contents: write',y)
            self.assertNotIn('secrets.',y)
            self.assertNotIn('pull_request_target',y)

    def test_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            source=folder/'source'
            source.mkdir()
            shutil.copytree(ROOT/'rebatecheck',source/'rebatecheck')
            for path in ('pyproject.toml','README.md','LICENSE'):
                shutil.copy(ROOT/path,source/path)
            env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
            env.update(PIP_DISABLE_PIP_VERSION_CHECK='1',PIP_NO_INDEX='1')
            def run(*args,code=0):
                p=subprocess.run(args,cwd=folder,env=env,timeout=75,capture_output=True)
                self.assertEqual(p.returncode,code,(p.stderr+p.stdout)[-1800:])
                self.assertNotIn(b"Package 'rebatecheck.sample' is absent", p.stdout+p.stderr)
                return p.stdout
            py=sys.executable
            run(py,'-m','pip','wheel','--no-build-isolation','--no-deps','--no-index','-w',folder,source)
            wheel,=folder.glob('*.whl')
            with zipfile.ZipFile(wheel) as z:
                self.assertIsNone(z.testzip())
                for resource in ('sample/claims.csv','sample/responses.csv','sample/postings.csv','style.css'):
                    self.assertEqual(z.read('rebatecheck/'+resource),(ROOT/'rebatecheck'/resource).read_bytes())
                self.assertNotIn('benchmarks/external.py',z.namelist())
            venv=folder/'env'
            run(py,'-m','venv','--without-pip',venv)
            scripts=venv/('Scripts' if os.name=='nt' else 'bin')
            python=scripts/('python.exe' if os.name=='nt' else 'python')
            run(py,'-m','pip','--python',python,'install','--no-index','--no-deps',wheel)
            result=run(scripts/('rebatecheck.exe' if os.name=='nt' else 'rebatecheck'),'check',ROOT/'rebatecheck/sample',code=1)
            self.assertEqual(len(json.loads(result)['exceptions']),3)
            run(python,'-c','from rebatecheck.web import Session; s=Session(); assert "Short credit" in s.change("/demo",{"version":s.version})[1]')
