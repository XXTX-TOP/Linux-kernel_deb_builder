from contextlib import redirect_stdout
import io
import json
import sys
import importlib.machinery
import importlib.util
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def load_tool():
    source = Path(__file__).resolve().parents[1] / "packaging/xkernel/xkernel"
    loader = importlib.machinery.SourceFileLoader("xkernel", str(source))
    spec = importlib.util.spec_from_loader("xkernel", loader)
    result = importlib.util.module_from_spec(spec)
    loader.exec_module(result)
    return result


x = load_tool()


def rel(n):
    return f"7.3.{n}-amd64-xxtxtop-desktop"


def version(revision):
    n = revision.split("-")[0].rsplit(".", 1)[1]
    pair = [f"linux-{kind}-{rel(n)} (= {revision})" for kind in ("image", "headers")]
    return SimpleNamespace(version=revision, origins=[SimpleNamespace(
        trusted=True, site="github.com", origin="XXTX", label="XXTX-Linux-Kernel")],
        record={"Depends": ", ".join(pair + ["xkernel"])})


def compare(a, b):
    def parts(v):
        return list(map(int, v.replace("-", ".").split(".")))
    return (parts(a) > parts(b)) - (parts(a) < parts(b))


class RepositoryTests(unittest.TestCase):
    def test_latest_and_specific_revisions(self):
        versions = list(map(version, ["7.3.6-9", "7.3.10-1", "7.3.6-10"]))
        self.assertEqual(x.select_version(versions, "stable", compare).version, "7.3.10-1")
        self.assertEqual(x.select_version(versions, "7.3.6", compare).version, "7.3.6-10")
        self.assertEqual(x.select_version(versions, "7.3.6-9", compare).version, "7.3.6-9")
        with self.assertRaises(x.Refused):
            x.select_version(versions, "unknown", compare)

    def test_ambiguous_or_untrusted_origins(self):
        v = version("7.3.6-1")
        self.assertTrue(x.trusted(v))
        v.origins.append(SimpleNamespace(site="local", trusted=True, origin="OTHER", label="XXTX-Linux-Kernel"))
        self.assertFalse(x.trusted(v))
        v.origins = [SimpleNamespace(site="", archive="now", origin="")]
        self.assertFalse(x.trusted(v))

    def test_exact_project_metapackage_pair(self):
        v = version("7.3.6-20")
        self.assertEqual(x.image_deps(v), (rel(6), "7.3.6-20"))
        v.record["Depends"] = v.record["Depends"].replace("linux-headers-7.3.6", "linux-headers-7.3.7")
        with self.assertRaises(x.Refused):
            x.image_deps(v)

    def test_install_uses_exact_versions_and_no_remove(self):
        v = version("7.3.6-1")
        names = [x.META, "linux-image-" + rel(6), "linux-headers-" + rel(6)]
        cache = {name: SimpleNamespace(installed=None, versions=[v]) for name in names}
        with tempfile.TemporaryDirectory() as tmp, patch.object(x, "STATE", Path(tmp)), \
                patch.object(x, "require_root"), patch.object(x.subprocess, "run") as run, \
                patch.object(x, "inventory", return_value=dict.fromkeys(names, v.version)):
            x.install(cache, "stable", False, compare)
            cmd = run.call_args.args[0]
            self.assertIn("--no-remove", cmd)
            self.assertEqual(cmd[-3:], [f"{name}={v.version}" for name in names])
            self.assertEqual(x.records("managed")[rel(6)], {"version": v.version})

    def test_reused_revision_pins_image_headers_and_tracks_the_installed_revision(self):
        old = version("7.3.6-2")
        new = version("7.3.6-15")
        new.record["Depends"] = old.record["Depends"]
        native = ["linux-image-" + rel(6), "linux-headers-" + rel(6)]
        pins = {x.META: new.version, **dict.fromkeys(native, old.version)}
        cache = {name: SimpleNamespace(installed=None, versions=[old]) for name in native}
        cache[x.META] = SimpleNamespace(installed=None, versions=[new])
        with tempfile.TemporaryDirectory() as tmp, patch.object(x, "STATE", Path(tmp)), \
                patch.object(x, "require_root"), patch.object(x.subprocess, "run") as run, \
                patch.object(x, "inventory", return_value=pins):
            x.install(cache, "stable", False, compare)
            self.assertEqual(run.call_args.args[0][-3:], [f"{n}={v}" for n, v in pins.items()])
            self.assertEqual(x.records("managed")[rel(6)]["version"], old.version)

    def test_reused_pair_rejects_other_upstream_newer_or_split_revision(self):
        latest = version("7.3.6-10")
        stable = latest.record["Depends"]
        for deps in (stable.replace("= 7.3.6-10", "= 7.3.6-11"), stable.replace("7.3.6", "7.3.5"),
                     stable.replace("= 7.3.6-10", "= 7.3.6-2", 1)):
            latest.record["Depends"] = deps
            with self.assertRaises(x.Refused):
                x.image_deps(latest)

    def test_mismatched_source_blocks_install(self):
        v, bad = version("7.3.6-1"), version("7.3.6-1")
        bad.origins[0].trusted = False
        pkg = SimpleNamespace(installed=None, versions=[v])
        cache = {x.META: pkg, "linux-image-" + rel(6): SimpleNamespace(versions=[bad])}
        with patch.object(x.subprocess, "run") as run, self.assertRaises(x.Refused):
            x.install(cache, "stable", False, compare)
        run.assert_not_called()


class RecoveryTests(unittest.TestCase):
    def test_proof_invalidated_by_changed_files_or_other_machine(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            with patch.object(x, "STATE", base / "state"), patch.object(x, "BOOT", base), \
                    patch.object(x, "MODULES", base / "modules"), patch.object(x, "machine_id", return_value="machine"):
                r = rel(5)
                (base / "modules" / r).mkdir(parents=True)
                for prefix in ["vmlinuz", "initrd.img"]:
                    (base / f"{prefix}-{r}").write_bytes(prefix.encode())
                pkgs = {"linux-image-" + r: "7.3.5-1"}
                proof = {"machine": "machine", "boot_time": 123, "boot_id": "some-id",
                         "identity": x.boot_identity(r, pkgs)}
                x.save(base / "state/boots" / (r + ".json"), proof)
                self.assertEqual(x.proven_backups(pkgs, rel(6)), [r])
                self.assertEqual(x.proven_backups(pkgs, r), [])
                with patch.object(x, "machine_id", return_value="other"):
                    self.assertEqual(x.proven_backups(pkgs, rel(6)), [])
                (base / f"initrd.img-{r}").write_bytes(b"regenerated")
                self.assertEqual(x.proven_backups(pkgs, rel(6)), [])

    def test_grub_normal_entry_exact_and_unique(self):
        r = rel(5)
        menu = f"""submenu 'Advanced' $menuentry_id_option 'gnulinux-advanced-uuid' {{
        menuentry 'Older' $menuentry_id_option 'gnulinux-{r}-advanced-uuid' {{
        }}
        menuentry 'Recovery' $menuentry_id_option 'gnulinux-{r}-recovery-uuid' {{
        }}
        }}"""
        self.assertEqual(x.grub_entry(menu, r), f"gnulinux-advanced-uuid>gnulinux-{r}-advanced-uuid")
        for bad_menu in ("", menu + "\n" + menu, menu.replace(r, r + "-extra")):
            with self.assertRaises(x.Refused):
                x.grub_entry(bad_menu, r)

    def test_cleanup_retains_running_latest_fallback_untried_and_meta(self):
        p = {f"linux-{kind}-{rel(i)}": f"7.3.{i}-1" for i in range(1, 10) for kind in ("image", "headers")}
        managed = {rel(i): {"version": f"7.3.{i}-1"} for i in range(1, 10)}
        ordered = [rel(5), rel(7), rel(3), rel(2), rel(1)]
        # A reinstalled revision cannot be recognized as the tracked installation.
        managed[rel(1)]["version"] = "7.3.1-2"
        self.assertEqual(x.cleanup_plan(p, rel(6), ordered, managed, rel(2), compare),
                         ["linux-image-" + rel(3), "linux-headers-" + rel(3)])
        for pkgs, run, backups in [(p, rel(6), []), (p, "other", ordered)]:
            with self.assertRaises(x.Refused):
                x.cleanup_plan(pkgs, run, backups, managed, rel(2), compare)

    def test_rollback_preview_does_not_change_bootloader(self):
        r = rel(5)
        with tempfile.TemporaryDirectory() as temp:
            boot = Path(temp)
            (boot / "grub").mkdir()
            (boot / "grub/grub.cfg").write_text(f"submenu x --id gnulinux-advanced-A {{\n"
                                                f"menuentry y --id gnulinux-{r}-advanced-A {{\n")
            with patch.object(x, "BOOT", boot), patch.object(x.subprocess, "run") as run:
                x.rollback(None, [r], False)
                run.assert_not_called()
                with self.assertRaises(x.Refused):
                    x.rollback(rel(99), [r], True)
                run.assert_not_called()



class CommandTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.running = rel(6)
        self.platform = {"id": "debian", "adapter": "apt-grub", "reasons": []}
        self.enterContext(patch.object(x, "platform_info", return_value=self.platform))
        self.enterContext(patch.object(x.os, "uname", return_value=SimpleNamespace(release=self.running)))
        self.enterContext(patch.object(x.os, "geteuid", return_value=0))
        for name in ("STATE", "BOOT", "MODULES"):
            self.enterContext(patch.object(x, name, self.root / name.lower()))
        self.cache = {}
        self.enterContext(patch.dict(sys.modules, {"apt": SimpleNamespace(Cache=lambda: self.cache),
                                                  "apt_pkg": SimpleNamespace(version_compare=compare)}))
        self.packages = {}
        self.inv = self.enterContext(patch.object(x, "inventory", side_effect=lambda: self.packages.copy()))
        self.run = self.enterContext(patch.object(x.subprocess, "run", return_value=SimpleNamespace(returncode=1)))
        self.enterContext(patch.object(x, "Path", side_effect=self.fixture_path))
        for path, value in (("/etc/machine-id", "a" * 32), ("/proc/sys/kernel/random/boot_id", "test-boot"),
                            ("/proc/cmdline", "BOOT_IMAGE=/boot/vmlinuz-" + self.running)):
            self.write(path, value)

    def fixture_path(self, path):
        return self.root / path.lstrip("/") if str(path).startswith(("/proc/", "/etc/")) else Path(path)

    def write(self, name, contents):
        path = self.fixture_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)

    def cli(self, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["xkernel", *args]), redirect_stdout(out):
            x.main()
        return out.getvalue()

    def package(self, n):
        r, v = rel(n), version(f"7.3.{n}-1")
        v.architecture = "amd64"
        self.packages["linux-image-" + r] = v.version
        self.packages["linux-headers-" + r] = v.version
        (x.MODULES / r).mkdir(parents=True)
        x.BOOT.mkdir(exist_ok=True)
        for name in ("vmlinuz-", "initrd.img-"):
            (x.BOOT / (name + r)).write_text(name + r)
        return v

    def grub(self, releases):
        menu = ['set default="${next_entry}"', "save_env next_entry", "submenu Advanced --id gnulinux-advanced-A {"]
        menu.extend(f"menuentry Linux --id gnulinux-{r}-advanced-A {{" for r in releases)
        (x.BOOT / "grub").mkdir(exist_ok=True, parents=True)
        (x.BOOT / "grub/grub.cfg").write_text("\n".join(menu))

    def test_readonly_commands_show_trusted_revisions_native_images_and_platform(self):
        old, latest = self.package(5), self.package(6)
        foreign = version("7.3.9-9")
        foreign.origins[0].trusted = False
        meta = self.cache[x.META] = SimpleNamespace(installed=None, versions=[latest, old, foreign])
        self.assertEqual(json.loads(self.cli("platform")), self.platform)
        self.assertIn("7.3.6-1 " + self.running + " 7.3.6-1 amd64", self.cli("list"))
        self.assertNotIn("7.3.9", self.cli("list"))
        self.assertIn("not installed", self.cli("check"))
        meta.installed = old
        self.assertIn("upgrade available", self.cli("check"))
        meta.installed = latest
        self.assertIn("up to date", self.cli("check"))
        self.assertIn(self.running, self.cli("installed"))
        self.assertNotIn("linux-headers", self.cli("installed"))
        self.assertIn("Verified local fallback(s): none", self.cli("status"))
        self.assertIn("Installed 7.3.6-1", self.cli("upgrade"))
        meta.versions = [foreign]
        with self.assertRaisesRegex(x.Refused, "No project versions"):
            self.cli("list")
        self.run.assert_not_called()

    def test_boot_proof_binds_local_boot_image_module_and_revision(self):
        meta = self.package(6)
        self.cache[x.META] = SimpleNamespace(installed=meta, versions=[meta])
        self.write("/proc/stat", "cpu 1 2\nbtime 1\n")
        with self.assertRaisesRegex(x.Refused, "Boot files changed"):
            self.cli("record-boot")
        self.assertEqual(x.records("boots"), {})
        boot_epoch = int((x.BOOT / ("initrd.img-" + self.running)).stat().st_ctime) + 10
        self.write("/proc/stat", f"btime {boot_epoch}\n")
        self.assertIn("Recorded successful local boot", self.cli("record-boot"))
        proof = x.records("boots")[self.running]
        self.assertEqual(proof["identity"], x.boot_identity(self.running, self.packages))
        self.assertEqual(proof["boot_time"], boot_epoch)
        self.assertEqual(proof["machine"], "a" * 32)
        self.assertEqual(x.records("managed")[self.running], {"version": meta.version})
        self.write("/proc/cmdline", "BOOT_IMAGE=/vmlinuz-unrelated")
        with self.assertRaisesRegex(x.Refused, "BOOT_IMAGE"):
            self.cli("record-boot")
        self.run.return_value.returncode = 0
        with self.assertRaisesRegex(x.Refused, "own root filesystem"):
            self.cli("record-boot")

    def test_one_time_rollback_uses_checked_storage_and_reads_back_exact_entry(self):
        self.package(6)
        self.package(5)
        old = rel(5)
        x.save(x.STATE / "boots" / (old + ".json"), {"boot_time": 19, "machine": "a"*32,
                                                     "identity": x.boot_identity(old, self.packages)})
        self.grub([old])
        entry = f"gnulinux-advanced-A>gnulinux-{old}-advanced-A"
        next_key = "next_entry=" + entry
        with patch.object(x, "confirm") as answer, patch.object(x, "output") as query:
            query.side_effect = ["next_entry=existing"]
            with self.assertRaisesRegex(x.Refused, "existing selection"):
                self.cli("rollback", "--apply")
            query.side_effect = ["", "lvm"]
            with self.assertRaisesRegex(x.Refused, "writable GRUB"):
                self.cli("rollback", "--apply")
            answer.assert_not_called()
            self.run.assert_not_called()
            query.side_effect = ["", "", "ext2", ""]
            with self.assertRaisesRegex(x.Refused, "did not confirm"):
                self.cli("rollback", old, "--apply")
            query.side_effect = ["", "", "ext2", next_key]
            self.assertIn("Next entry set", self.cli("rollback", "--apply"))
            self.run.assert_called_with(["grub-reboot", entry], check=True)

    def test_clean_rechecks_held_and_changed_inputs_before_removal(self):
        self.package(6)
        for n in (3, 4, 5):
            v = self.package(n)
            r = rel(n)
            x.save(x.STATE / "boots" / (r + ".json"), {"machine": "a"*32, "boot_time": n,
                                                       "identity": x.boot_identity(r, self.packages)})
            x.save(x.STATE / "managed" / (r + ".json"), {"version": v.version})
        self.grub([rel(3), rel(5)])  # The recorded 7.3.4 kernel has no GRUB entry.
        targets = ["linux-image-" + rel(3), "linux-headers-" + rel(3)]
        with patch.object(x, "output", return_value="") as query, patch.object(x, "confirm") as answer:
            self.assertIn(", ".join(targets), self.cli("clean"))
            query.return_value = targets[0]
            with self.assertRaisesRegex(x.Refused, "held package"):
                self.cli("clean", "--apply")
            answer.assert_not_called()
            query.return_value = ""
            answer.side_effect = lambda _: self.grub([rel(5)])
            with self.assertRaisesRegex(x.Refused, "state changed"):
                self.cli("clean", "--apply")
            self.run.assert_not_called()
            self.grub([rel(3), rel(5)])
            answer.side_effect = None
            self.cli("clean", "--apply")
            self.run.assert_called_once_with(["dpkg", "--remove", *targets], check=True)

    def test_partial_install_never_creates_management_receipt(self):
        v = self.package(6)
        for name in (x.META, "linux-image-" + self.running, "linux-headers-" + self.running):
            self.cache[name] = SimpleNamespace(installed=None, versions=[v])
        with self.assertRaisesRegex(x.Refused, "Install .* first"):
            self.cli("upgrade")
        self.run.assert_not_called()
        with self.assertRaisesRegex(x.Refused, "complete selected release"):
            self.cli("install", v.version)
        self.assertEqual({}, x.records("managed"))

    def test_inventory_filters_uninstalled_and_foreign_architecture_packages(self):
        self.inv.side_effect = None
        raw = "installed\tlinux-image-1\t1-2\tamd64\ninstalled\tforeign\t1-4\tarm64\nconfig-files\told\t1\tamd64"
        module = load_tool()
        with patch.object(module.subprocess, "check_output", side_effect=[raw, "amd64\n"]):
            self.assertEqual(module.inventory(), {"linux-image-1": "1-2"})


if __name__ == "__main__":
    unittest.main()
