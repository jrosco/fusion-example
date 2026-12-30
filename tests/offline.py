"""Run from the repo root under WSL/Linux with a Phase 6 Fusion CLI on PATH."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = shutil.which(os.environ.get('FUSION_BIN', 'fusion'))
if not CLI:
    raise SystemExit('Set FUSION_BIN to the Phase 6 Fusion executable')
CLI = Path(CLI).resolve()


class Example(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.binary = Path(build.name) / 'config'
        sp.run(['blood', 'build', 'config.main', '-o', cls.binary], cwd=ROOT, check=True)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(HOME=temp.name, PATH='/usr/bin:/bin', GIT_CONFIG_NOSYSTEM='1',
                        GIT_ALLOW_PROTOCOL='file', GIT_TERMINAL_PROMPT='0')
        (self.root / 'objects').mkdir()
        shutil.copy(self.binary, self.root / 'config')
        for kind in ['s3', 'iam']:
            stub = self.root / kind
            shutil.copy(ROOT/'tests/mock_provider.py', stub)
            stub.chmod(0o700)
            self.cli('plugin', 'install', 'aws/'+kind, stub)
        raw = sp.check_output(['./config'], cwd=self.root, env=self.env)
        self.stacks = {s['name']: s['resources'] for s in json.loads(raw)}

    def cli(self, *args, ok=True):
        result = sp.run([CLI, *args], cwd=self.root, env=self.env, timeout=20,
                        capture_output=True, text=True, stdin=sp.DEVNULL)
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        return result.stdout if ok else result.stdout + result.stderr

    def events(self):
        return (self.root/'events').read_text().splitlines()

    def test_declarations(self):
        for stack in ['dev', 'prod']:
            role, bucket = self.stacks[stack]
            self.assertEqual(bucket['depends_on'], [role['id']])
            self.assertEqual(json.loads(bucket['config'])['Bucket']['lifecycle'][0]['expiration_days'], 30)
        self.assertIn('lifecycle', self.stacks)
        self.assertIn('reports', self.stacks)

    def test_lifecycle(self):
        resources = self.stacks['lifecycle']
        role = next(r for r in resources if r['provider']=='aws/iam')
        protected = next(r for r in resources if r['lifecycle']['prevent_destroy'])
        retained = next(r for r in resources if r['lifecycle']['retain_on_delete'])
        self.assertEqual(protected['depends_on'], [role['id']])
        self.cli('apply', 'lifecycle', '--parallelism', '2', '--auto-apply')
        events = self.events()
        self.assertLess(events.index('apply '+role['id'].split(':')[1]+' end'),
                        events.index('apply '+protected['id'].split(':')[1]+' start'))
        self.assertEqual([e.split()[-1] for e in events[:2]], ['start', 'start'])
        self.assertEqual(json.loads(self.cli('plan','lifecycle','--json'))['operations'], [])
        self.cli('apply','lifecycle','--auto-apply')
        self.assertIn('prevent_destroy',self.cli('destroy','lifecycle','--auto-apply',ok=False))
        # Exercise edits to the emitted manifest without editing the real config.
        def edit(items):
            data = json.dumps([dict(name='lifecycle', resources=items)])
            (self.root/'config').write_text('#!/usr/bin/python3\nprint(' + repr(data) + ')\n')
        edit([r for r in resources if r != protected])
        self.assertIn('prevent_destroy',self.cli('apply','lifecycle','--auto-apply',ok=False))
        protected['lifecycle']['prevent_destroy'] = False
        edit(resources)
        self.assertIn('allow-unprotect',self.cli('apply','lifecycle','--auto-apply',ok=False))
        self.cli('apply','lifecycle','--allow-unprotect','--auto-apply')
        self.assertEqual(self.events(), events)
        self.cli('destroy','lifecycle','--auto-apply')
        name = retained['id'].split(':')[1]
        self.assertNotIn('destroy '+name+' start',self.events())
        self.assertEqual([p.name for p in (self.root/'objects').iterdir()], ['s3-'+name])
        self.assertIn('resources (0)', self.cli('show','lifecycle'))

    def test_plans_and_outputs(self):
        self.cli('plan','reports',ok=False)
        report = json.loads(self.cli('plan','dev','--json','--out','dev.fplan'))
        self.assertEqual(report['summary']['create'], 2)
        self.assertEqual(json.loads(self.cli('plan','show','dev.fplan','--json')), report)
        self.cli('apply','dev','--plan','dev.fplan','--auto-apply')
        events = self.events()
        self.assertIn('stale',self.cli('apply','dev','--plan','dev.fplan','--auto-apply',ok=False))
        self.assertEqual(self.events(),events)
        self.cli('apply','reports','--auto-apply')
        name = self.stacks['reports'][0]['id'].split(':')[1]
        bucket = json.loads((self.root/'objects'/('s3-'+name)).read_text())['Bucket']
        source = self.stacks['dev'][1]['id'].split(':')[1]
        self.assertIn(dict(key='source-arn',value='arn:aws:s3:::'+source),bucket['tags'])
        self.assertEqual(json.loads(self.cli('plan','reports','--json'))['operations'],[])

    def test_partial_failure(self):
        role, bucket = self.stacks['dev']
        (self.root/'fail-next-s3').touch()
        self.assertIn('InjectedFailure',self.cli('apply','dev','--auto-apply',ok=False))
        self.assertIn('resources (1)',self.cli('show','dev'))
        changes = json.loads(self.cli('plan','dev','--json'))['operations']
        self.assertEqual([item['id'] for item in changes], [bucket['id']])
        self.cli('apply','dev','--auto-apply')
        self.assertEqual(self.events().count('apply '+role['id'].split(':')[1]+' start'), 1)
        self.assertEqual(json.loads(self.cli('plan','dev','--json'))['operations'], [])

    def test_git(self):
        def git(*args):
            sp.run(['git',*args], cwd=self.root, env=self.env, check=True)
        git('init','-q')
        git('init','--bare','-q','remote.git')
        git('remote','add','origin',str(self.root/'remote.git'))
        (self.root/'fusion.json').write_text('{"backend":"git"}')
        self.cli('apply','dev','--auto-apply')
        self.assertEqual(json.loads(self.cli('plan','dev','--json'))['operations'],[])
        git('show-ref','--verify','--quiet','refs/fusion/dev')


if __name__ == '__main__':
    unittest.main()
