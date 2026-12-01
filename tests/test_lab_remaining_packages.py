import contextlib
import hashlib
import io
import runpy
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]


class HeaderAbiEntrypoint(unittest.TestCase):
    def test_headers_must_contain_modpost_and_all_tools_must_import_compatible_symbols(self):
        script = ROOT / 'scripts/check-header-abi.py'
        cases = [
            ('headers/scripts/mod/modpost', 'GLIBC_2.35', 0, None),
            ('headers/scripts/mod/modpost', 'GLIBC_2.36', 0, 'Unsupported libc'),
            ('headers/other/tool', 'GLIBC_2.35', 0, 'Missing ELF modpost'),
            ('headers/scripts/mod/modpost', 'GLIBC_2.35', 1, 'Cannot unpack'),
        ]
        for executable, version, status, error in cases:
            with self.subTest(executable=executable, version=version, status=status):
                stream = io.BytesIO()
                with tarfile.open(fileobj=stream, mode='w') as archive:
                    folder = tarfile.TarInfo('headers')
                    folder.type = tarfile.DIRTYPE
                    archive.addfile(folder)
                    for name, data in [(executable, b'\x7fELFbinary payload'), ('headers/Makefile', b'# Makefile')]:
                        entry = tarfile.TarInfo(name)
                        entry.size = len(data)
                        archive.addfile(entry, io.BytesIO(data))
                stream.seek(0)
                unpack = MagicMock()
                unpack.__enter__.return_value = unpack
                unpack.stdout = stream
                unpack.wait.return_value = status

                def readelf(args, **kwargs):
                    self.assertEqual(args[:3], ['readelf', '--version-info', '--wide'])
                    self.assertEqual(Path(args[-1]).read_bytes(), b'\x7fELFbinary payload')
                    return subprocess.CompletedProcess(args, 0, f"Version needs section '.gnu.version_r'\n    Name: {version}\n")

                with patch.object(sys, 'argv', [str(script), 'headers.deb']), patch('subprocess.Popen', return_value=unpack), patch('subprocess.run', readelf), contextlib.redirect_stdout(io.StringIO()):
                    with self.assertRaisesRegex(SystemExit, error) if error else contextlib.nullcontext():
                        runpy.run_path(str(script), run_name='__main__')


class RecoveredPackageEvidence(unittest.TestCase):
    def cli(self, *args):
        script = ROOT / 'scripts/recover-archive.py'
        with patch.object(sys, 'argv', [str(script), *map(str, args)]), contextlib.redirect_stdout(io.StringIO()):
            runpy.run_path(str(script), run_name='__main__')

    def test_zip_and_complete_manifest_are_verified_at_the_cli(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            archive = root / 'bundle.zip'
            payload = b'package bytes'
            checksum = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(archive, 'w') as out:
                out.writestr('release/image.deb', payload)
                out.writestr('release/SHA256SUMS', f'{checksum}  image.deb\n')
            self.cli('zip', archive, root / 'verified')
            self.cli('verify', root / 'verified')
            for manifest, message in [(f'{checksum}  image.deb\n' * 2, 'Invalid checksum filename'),
                                      ('invalid', 'Unsupported checksum'),
                                      (f'{"0"*64}  image.deb\n', 'Checksum mismatch')]:
                with self.subTest(message=message):
                    (root / 'verified/release/SHA256SUMS').write_text(manifest)
                    with self.assertRaisesRegex(ValueError, message):
                        self.cli('verify', root / 'verified')

    def test_legacy_changes_requires_one_exact_digest_record_per_binary(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            deb = root / 'image.deb'
            deb.write_bytes(b'a')
            line = f' {hashlib.sha256(b"a").hexdigest()} 1 image.deb\n'
            header = 'Version: 7-1\nArchitecture: arm64\nChecksums-Sha256:\n'
            changes = root / 'fixture.changes'
            changes.write_text(header + line)
            self.cli('legacy-debs', root, '7-1', 'arm64')
            for value, message in [(header + line * 2, 'Duplicate'), (header + ' malformed', 'Invalid .changes'),
                                   (header.replace('Checksums-Sha256', 'Missing') + line, 'SHA-256 table')]:
                changes.write_text(value)
                with self.assertRaisesRegex(ValueError, message):
                    self.cli('legacy-debs', root, '7-1', 'arm64')


class LegacyEntrypoints(unittest.TestCase):
    def test_matching_packages_require_native_fields_and_removal_protects_active_image(self):
        script = ROOT / 'installandremove.py'
        with tempfile.TemporaryDirectory() as name:
            root = Path(name).resolve()
            image, headers = (root / (n + '.deb') for n in ['kernel', 'hdr'])
            image.touch()
            headers.touch()
            metadata = {str(image): {'Package': 'linux-image-7.1', 'Architecture': 'arm64', 'Version': '7.1-1'},
                        str(headers): {'Package': 'linux-headers-7.1', 'Architecture': 'arm64', 'Version': '7.1-1'}}

            def dpkg(args, **kwargs):
                return 'arm64' if args[0] == 'dpkg' else metadata[args[2]][args[3]]

            with patch('subprocess.check_output', dpkg), patch('subprocess.call', return_value=0) as execute, patch('os.geteuid', return_value=1000), patch('platform.release', return_value='7.1'), contextlib.redirect_stderr(io.StringIO()):
                def cli(*args):
                    with patch.object(sys, 'argv', [str(script), *map(str, args)]), self.assertRaises(SystemExit) as result:
                        runpy.run_path(str(script), run_name='__main__')
                    return result.exception.code
                self.assertEqual(cli('install', image, headers), 0)
                execute.assert_called_once_with(['sudo', '--', 'apt', 'install', '--', str(image), str(headers)])
                self.assertEqual(cli('purge', 'linux-image-7.1', 'linux-headers-7.1'), 2)
                metadata[str(headers)]['Architecture'] = 'amd64'
                self.assertEqual(cli('install', image, headers), 2)
                self.assertEqual(execute.call_count, 1)

    def test_viewer_shows_distinct_channels_and_running_kernel(self):
        script = ROOT / 'legacy/version_viewer.py'
        tool = runpy.run_path(str(script))
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            (directory / 'stable.txt').write_text('7.3.7\n')
            (directory / 'mainline.txt').write_text('')
            self.assertEqual(tool['read_snapshots'](directory), [('stable', '7.3.7'), ('mainline', '无记录'), ('longterm', '无记录')])
        ui = MagicMock()
        with patch.dict(sys.modules, tkinter=ui), patch('platform.release', return_value='running'):
            runpy.run_path(str(script), run_name='__main__')
        labels = [call.kwargs['text'] for call in ui.ttk.Label.call_args_list]
        self.assertEqual(labels[::2], ['stable', 'mainline', 'longterm', '本机内核'])
        self.assertEqual(labels[-1], 'running')
        ui.Tk.return_value.mainloop.assert_called_once()
