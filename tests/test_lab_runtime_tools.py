import csv
import hashlib
import http.server
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'scripts'


class RuntimeTools(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_upstream_kunit_result_names_status_and_missing_suite(self):
        out = self.root/'lab-output'
        out.mkdir()
        def group(name, *cases):
            return dict(name=name, sub_groups=[], test_cases=[dict(name=n,status=s) for n,s in cases])
        data = dict(name='kernel', test_cases=[], sub_groups=[
            group('list-kunit-test', ('list_add','PASS')), group('memcpy',('copy','PASS'),('unsupported','SKIP'))])
        for state in ('success','failure'):
            with self.subTest(state=state):
                if state != 'success':
                    data['sub_groups'].pop()
                (out/'kunit.json').write_text(json.dumps(data))
                run = subprocess.run([sys.executable, SCRIPTS/'lab/kunit-report.py', state], cwd=self.root)
                self.assertEqual(run.returncode, int(state=='failure'))
                report = json.loads((out/'report.json').read_text())
                tests = {r['name']:r for r in report['tests']}
                self.assertEqual(tests['kernel/list-kunit-test/list_add']['status'], 'PASS')
                if state == 'success':
                    self.assertEqual(tests['kernel/memcpy/unsupported']['status'], 'SKIP')
                else:
                    self.assertEqual(tests['memcpy']['status'], 'ERROR')
                    self.assertEqual(tests['kunit-runner']['detail'], 'failure')

    @unittest.skipUnless(sys.platform=='linux', 'requires Linux /proc and /sys')
    def test_real_resource_sampler_links_quantities_to_timestamped_csv_and_svg(self):
        subprocess.run([sys.executable,SCRIPTS/'xao/resources.py',self.root,'--interval','0.1','--limit','0.25'],
                       check=True, timeout=15)
        report = json.loads((self.root/'report.json').read_text())
        with (self.root/'resources.csv').open() as stream:
            csv_rows = list(csv.DictReader(stream))
        self.assertGreaterEqual(report['sample_count'], 1)
        self.assertEqual(report['sample_count'],len(csv_rows))
        self.assertEqual([float(r['seconds']) for r in csv_rows], [r[0] for r in report['resource_series']['samples']])
        self.assertEqual(report['peak']['memory_gib'], max(float(r['memory_gib']) for r in csv_rows))
        self.assertGreater(report['peak']['free_disk_gib'],0)
        chart = ET.parse(self.root/'resources.svg').getroot()
        self.assertGreater(len(chart.findall('.//{http://www.w3.org/2000/svg}polyline')),0)

    @unittest.skipUnless(shutil.which('qemu-system-x86_64'), 'requires QEMU system emulator')
    def test_paused_qemu_and_loopback_download_are_verified_together(self):
        data = b'Kernel Lab local fixture\n'*120
        payload = self.root/'asset.bin'
        payload.write_bytes(data)
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != '/asset.bin':
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header('Content-Length',str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            def log_message(self, *args):
                pass
        service = self.enterContext(http.server.HTTPServer(('127.0.0.1',0),Handler))
        thread = threading.Thread(target=service.serve_forever,daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(service.shutdown)
        qmp = self.root/'qmp'
        cmd = ['qemu-system-x86_64','-machine','pc,accel=tcg','-S','-nodefaults','-no-user-config',
               '-display','none','-nic','none','-serial','none','-monitor','none','-qmp',f'unix:{qmp},server=on,wait=off']
        with subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE) as machine:
            try:
                out = self.root/'observations.json'
                subprocess.run([sys.executable,SCRIPTS/'xao/service-probe.py',qmp,payload,out,'--port',
                                str(service.server_port)],check=True,timeout=45)
            finally:
                machine.terminate()
                machine.wait(timeout=10)
        record=json.loads(out.read_text())
        self.assertIn(record['state_before'],('paused','prelaunch'))
        self.assertEqual(record['state_after'],'running')
        self.assertEqual((record['vcpus'],record['http_bytes'],record['sha256']), (1,len(data),hashlib.sha256(data).hexdigest()))
