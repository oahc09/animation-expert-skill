"""Offline collector tests: every device and subprocess below is a fixture."""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from argparse import Namespace
from contextlib import redirect_stdout
from unittest import TestCase, mock

from tools import device_suite

SERIAL = 'FAKE-LAB-serial-0101'
KEY = hashlib.sha256(SERIAL.encode()).hexdigest()[:12]


class DeviceEvidencePrivacy(TestCase):
    def test_suite_child_gets_identifier_but_exports_do_not(self):
        for child_exit in (0, 7):
            with self.subTest(child_exit=child_exit), tempfile.TemporaryDirectory() as tmp:
                parent = Path(tmp)
                child = parent / 'fake-python'
                child.write_text("""#!/usr/bin/env python3
import os,sys
assert '--serial' not in sys.argv or sys.argv[sys.argv.index('--serial')+1]==os.environ['FAKE_SERIAL']
sys.stdout.buffer.write(b'payload\\xff '+os.environ['FAKE_SERIAL'].encode()+b' end')
sys.exit(int(os.environ['CHILD_EXIT']))
""")
                child.chmod(0o700)
                info = dict(device='Mock-'+KEY, physical=False, build='fake-apk')
                out = parent / ('path-'+SERIAL)
                args = Namespace(serial=SERIAL, identify=False, budgets=None, out=out)
                console = io.StringIO()
                with mock.patch.object(device_suite, 'device_info', return_value=info), \
                     mock.patch.object(device_suite, 'check_apk', return_value={'apk':'fake-apk'}), \
                     mock.patch.object(sys, 'executable', str(child)), \
                     mock.patch.dict(os.environ, FAKE_SERIAL=SERIAL, CHILD_EXIT=str(child_exit)), \
                     redirect_stdout(console):
                    if child_exit:
                        with self.assertRaises(RuntimeError) as failed:
                            device_suite.run(args)
                        message = str(failed.exception)
                    else:
                        self.assertEqual(device_suite.run(args), 3)
                        message = ''
                folder = out / KEY
                summary = json.loads((folder / 'summary.json').read_bytes())
                log = (folder / 'stress.stdout.log').read_bytes()
                self.assertNotIn(SERIAL, message+console.getvalue()+(folder/'summary.json').read_text())
                self.assertNotIn(SERIAL.encode(), log)
                self.assertIn(KEY.encode(), log)
                if child_exit:
                    self.assertIn('stress failed (7)', message)
                self.assertIn(b'payload\xff ', log)
                self.assertEqual(summary['status'], 'FAIL' if child_exit else 'BLOCKED')
                self.assertEqual(summary['steps'][0]['exit'], child_exit)
                self.assertEqual(summary['files'][KEY+'/stress.stdout.log'], hashlib.sha256(log).hexdigest())

    def test_actual_stress_cli_with_fake_adb(self):
        for mode in ('pass', 'failure-log', 'failure-preflight'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                base = Path(tmp)
                adb = base / 'adb'
                adb.write_text("""#!/usr/bin/env python3
import os, sys
s=os.environ['FAKE_SERIAL']
assert sys.argv[1:3]==['-s', s]
cmd=sys.argv[3:]
if cmd[0]=='logcat':
    print('feedback uniform+texture source='+s)
    if os.environ['MODE']=='failure-log': print('FAILED fixture '+s)
    print('created generation=1 glObjects=5')
    print('draw generation=1 scene=1')
    print('release generation=1 glObjects=0')
    print('destroy inFlight=0 packets=0')
elif os.environ['MODE']=='failure-preflight':
    sys.exit(7)
elif cmd[1]=='pidof': print('123')
elif cmd[1:]==['wm','size']: print('16x16')
elif cmd[-1]=='ro.product.model': print('fixture')
else: print('0')
""")
                adb.chmod(0o700)
                out = base / ('path-'+SERIAL) / 'stress.json'
                proc = subprocess.run([sys.executable,'-m','tools.android_stress','--serial',SERIAL,
                        '--cycles','0','--recreates','0','--out',str(out)],
                        env={**os.environ,'MODE':mode,'FAKE_SERIAL':SERIAL,'PATH':str(base)+os.pathsep+os.environ['PATH']},
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=12)
                self.assertEqual(proc.returncode==0, mode=='pass', proc.stdout)
                archived = b''.join(p.read_bytes() for p in out.parent.glob('*'))
                self.assertNotIn(SERIAL.encode(), proc.stdout + archived)
                if mode=='failure-log':
                    self.assertIn(b'FAILED fixture', proc.stdout)
                elif mode=='failure-preflight':
                    self.assertIn(b'exit status 7', proc.stdout)
                if out.exists():
                    info = json.loads(out.read_bytes())
                    self.assertIn(KEY,out.read_text())
                    self.assertEqual(info['draws'], int(mode=='pass'))
                    self.assertEqual(info['destroys'], int(mode=='pass'))
