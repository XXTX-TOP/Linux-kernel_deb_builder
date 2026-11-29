import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("openwrt_build", Path(__file__).resolve().parents[1] / "openwrt/build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)


class FirmwareTests(unittest.TestCase):
    def test_conflict_and_firmware_identity(self):
        for target, device, edition, feature in [
            ("x86/64", "generic", "performance", "sqm"),
            ("mediatek/filogic", "generic", "virtual", ""),
            ("x86/64", "generic;uname", "standard", ""),
            ("x86/64", "generic", "standard", "../../packages"),
        ]:
            with self.subTest(target=target, feature=feature), self.assertRaises(ValueError):
                build.selections(target, device, edition, feature)
        features, packages = build.selections("x86/64", "generic", "engineer", "sqm")
        self.assertIn("luci-app-sqm", packages)
        self.assertNotIn("offload", features)

    def test_verification_rejects_other_signer_and_ambiguous_archive(self):
        with self.assertRaises(ValueError):
            build.signature("[GNUPG:] VALIDSIG OTHER", build.BUILDSIGNER)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sums"
            path.write_text(("0"*64 + " *profiles.json\n") * 2)
            with self.assertRaises(ValueError):
                build.checksums(path)


class RequestTests(unittest.TestCase):
    def test_stale_approval_and_untrusted_writer(self):
        import sys
        from unittest.mock import patch
        import runpy
        with patch.dict(sys.modules, {'build':build}):
            authorize = runpy.run_path(str(Path(build.__file__).with_name('request.py')))['inputs']
        fields = zip(('OpenWrt version','Target','Device profile','Firmware edition','Engine','Extra features'),
                     ('25.12.6','x86/64','generic','standard','imagebuilder','_No response_'))
        issue = dict(number=17,state='open',body='\n'.join('### '+k+'\n'+v for k,v in fields))
        event = dict(action='created',issue=issue,comment={'body':'/openwrt build'})
        self.assertEqual(authorize(event,issue,'write')['target'],'x86/64')
        for live,permission in ((issue,'read'),(dict(issue,body=issue['body']+' edited'),'admin')):
            with self.assertRaises(ValueError):
                authorize(event,live,permission)
