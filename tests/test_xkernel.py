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


if __name__ == "__main__":
    unittest.main()
