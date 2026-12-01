"""Exercise the upgrade trial controller with two scripted guest boots and a temporary disk."""
import gzip
import hashlib
import json
from pathlib import Path
import re
import runpy
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys,'path',[str(ROOT/'openwrt'),*sys.path]):
    upgrade=runpy.run_path(str(ROOT/'openwrt/upgrade-lab.py'))['verify']

GREETING=b'Please press Enter to activate this console\n'
STOCK='11111111-1111-1111-1111-111111111111'
UPDATED='22222222-2222-2222-2222-222222222222'


class UpgradeTrial(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.firmware=self.root/'firmware'
        self.report=self.root/'report'
        self.firmware.mkdir()
        self.report.mkdir()
        self.name='openwrt-fixture-ext4-combined.img.gz'
        self.kernel=dict(version='6.12.112',release='1',vermagic='a'*32)
        self.package=f"6.12.112~{self.kernel['vermagic']}-r1"
        self.payload=gzip.compress(b'fixture candidate\n')
        self.receipt=dict(target='x86/64',version='25.12.6',mode='full',features=['diagnostics'],
                          kernel=self.kernel,kernel_package={'version':self.package},images=[dict(name=self.name,type='combined',
                          filesystem='ext4',sha256=hashlib.sha256(self.payload).hexdigest())])
        (self.firmware/self.name).write_bytes(self.payload)
        (self.firmware/'upgrade.json').write_text(json.dumps(self.receipt))
        self.process=MagicMock()
        self.process.__enter__.return_value=self.process
        self.process.poll.return_value=None
        self.diagnosis=Mock()
        self.after=False
        self.nonce=None
        self.changed=False
        self.log=self.report/'upgrade-console.log'
        self.log.write_bytes(GREETING)

    def serial(self, sock, cmd, *args):
        if 'cat /proc/sys/kernel/random/boot_id' in cmd:
            return 0,UPDATED if self.after else STOCK
        if 'if [ -f /lib/apk/db/installed' in cmd:
            return 0,self.package
        if cmd=='command -v iperf3':
            return 1,''
        if 'sysupgrade -T' in cmd:
            self.nonce=re.search(r'echo ([a-f0-9]{32}) > /etc/xxtx-upgrade-trial',cmd)[1]
            self.assertIn('sysupgrade -b',cmd)
            return 0,'etc/xxtx-upgrade-trial'
        if 'sleep 3; sysupgrade ' in cmd:
            self.after=True
            with self.log.open('ab') as log:
                log.write(GREETING)
            return 0,''
        if cmd.startswith('. /etc/openwrt_release'):
            witness='missing' if self.changed else self.nonce
            return 0,f'25.12.6 x86/64 6.12.112 {witness}'
        if 'iperf3 --version' in cmd:
            return 0,'iperf3'
        self.fail(f'unexpected serial request {cmd}')

    def execute(self):
        helpers=upgrade.__globals__
        def metadata(version,target,work):
            self.assertEqual((version,target),('25.12.6','x86/64'))
            return 'offline',{},dict(linux_kernel=self.kernel,profiles={'generic':{'images':[{'name':self.name}]}})
        def asset(_,__,name,out):
            self.assertEqual(name,self.name)
            out.write_bytes(gzip.compress(b'fixture stock\n'))
            return out
        def disk_tool(command,*args):
            if command=='truncate':
                self.assertEqual(args[0],'-s')
                with args[-1].open('wb') as raw:
                    raw.truncate(int(args[1]))
            else:
                self.assertEqual(command,'mkfs.ext4')
                self.assertEqual((args[-2]/'upgrade.img.gz').read_bytes(),self.payload)
        def start_vm(args):
            self.assertEqual(args[0],'qemu-system-x86_64')
            self.assertEqual(args[args.index('-nic')+1],'none')
            self.assertIn('readonly=on',args[-1])
            return self.process
        with patch.dict(helpers,metadata=metadata,asset=asset,run=disk_tool,serial=self.serial,collect_failure=self.diagnosis), \
                patch.object(helpers['subprocess'],'Popen',side_effect=start_vm):
            return upgrade(self.firmware,self.report)

    def test_two_distinct_boots_with_retained_marker_and_installed_package(self):
        row=self.execute()
        self.assertEqual(row['status'],'PASS')
        info=row['detail']
        self.assertEqual((info['before'],info['after'],info['retained']), (STOCK,UPDATED,True))
        self.assertEqual(info['kernel_packages'],{'stock':self.package,'candidate':self.package})
        self.assertEqual(info['feature_witness'],{'binary':'iperf3','present_in_stock':False,'present_after_upgrade':True})
        self.assertEqual((self.report/'upgrade-preflight.log').read_text(),'etc/xxtx-upgrade-trial')
        self.process.terminate.assert_called_once()
        self.diagnosis.assert_not_called()

    def test_lost_marker_collects_diagnostics_and_stops_guest(self):
        self.changed=True
        with self.assertRaisesRegex(RuntimeError,'retained configuration mismatch'):
            self.execute()
        self.process.terminate.assert_called_once()
        self.diagnosis.assert_called_once()

    def test_changed_image_rejected_before_vm_creation(self):
        (self.firmware/self.name).write_bytes(b'incomplete')
        with self.assertRaisesRegex(ValueError,'digest differs'):
            self.execute()
        self.process.terminate.assert_not_called()
