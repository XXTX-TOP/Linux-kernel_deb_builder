import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build_action.sh"
MEASURE = runpy.run_path(str(ROOT / "scripts/kbuild-observe.py"))


def shell(code, *arguments, env=None, check=True):
    return subprocess.run(["bash", "-c", 'source "$1"; shift; ' + code, "_", str(BUILD), *arguments],
                          text=True, capture_output=True, check=check, env={**os.environ, **(env or {})})


class KbuildTests(unittest.TestCase):
    def test_configure_exports_recursive_host_tool_rules_to_kbuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project, work = root / "project", root / "work"
            (project / "scripts").mkdir(parents=True)
            (project / "packaging").symlink_to(ROOT / "packaging", target_is_directory=True)
            work.mkdir()
            (work / "Makefile").write_text("all:\n\t@echo $(HOSTLDLIBS_modpost)\n")
            (project / "scripts/configure-kernel.sh").write_text('make -s -C "$KBUILD_OUTPUT/.."\n')
            observed = shell('repo=$1; work=$2; compiler=gcc; arch=arm64; profile=minimal; configure', project, work)
            self.assertEqual(observed.stdout.strip(), "-static")

    def test_native_config_and_feature_audit_use_the_object_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            src, out, tools = work / "linux", work / "out", work / "bin"
            (src / "scripts").mkdir(parents=True)
            out.mkdir()
            tools.mkdir()
            program = {
                tools / "make": '#!/bin/sh\nprintf "%s\\n" "$@" >> "$CALLS"\n'
                                'case "$*" in *alldefconfig*) cp "$KBUILD_OUTPUT/.minimal.config" "$KBUILD_OUTPUT/.config";; esac\n',
                src / "scripts/config": '#!/bin/sh\ntest "$1" = --file && test "$2" = "$KBUILD_OUTPUT/.config"\n',
                tools / "python3": '#!/bin/sh\ntest "$4" = "$KBUILD_OUTPUT/.config" && touch "$5"\n',
            }
            for filename, content in program.items():
                filename.write_text(content)
                filename.chmod(0o755)
            calls = work / "calls"
            env = {**os.environ, "PATH": str(tools) + os.pathsep + os.environ["PATH"], "KBUILD_OUTPUT": str(out),
                   "KERNEL_CC": "ccache clang", "CALLS": str(calls)}
            subprocess.run(["bash", ROOT / "scripts/configure-kernel.sh", "arm64", "minimal"], env=env, cwd=src, check=True)
            self.assertTrue((out / "config-features.tsv").is_file())
            self.assertFalse((src / ".config").exists())
            self.assertGreaterEqual(calls.read_text().splitlines().count("CC=ccache clang"), 2)
            self.assertIn(f"O={out}", calls.read_text().splitlines())

    def test_cache_stats_are_scoped_to_one_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "stats"
            log.write_text("# foo.c\ncache_miss\ndirect_cache_miss\nlocal_storage_read_miss\n"
                           "# bar.c\ndirect_cache_hit\n# baz.c\npreprocessed_cache_hit\n")
            result = MEASURE["cache_record"](log)
            self.assertEqual((result["cacheable_calls"], result["misses"], result["hit_percent"]), (3, 1, 66.67))
            log.write_text("# unsupported\ncalled_for_link\n")
            self.assertIsNone(MEASURE["cache_record"](log)["hit_percent"])

    def test_job_profiles_and_limits(self):
        for requested, cpu, available, expected in [("auto", 4, 16, 4), ("8", 4, 16, 8), ("8", 2, 16, 4),
                                                    ("6", 4, 4, 4), ("5", 4, 16, 5), ("4", 8, 1, 1)]:
            with self.subTest(requested=requested, cpu=cpu, available=available):
                run = shell('job_count "$@"', str(cpu), str(available * 1024 * 1024), requested)
                self.assertEqual(int(run.stdout), expected)
        for key, value in [("USE_CCACHE", "yes"), ("CCACHE_MAXSIZE", "10G"), ("DEB_COMPRESSION", "custom"),
                           ("BUILD_JOBS", "128"), ("KBUILD_INCREMENTAL_TEST", "verbose")]:
            self.assertEqual(shell("compiler=gcc; build_options", env={key: value}, check=False).returncode, 2)

    def test_dpkg_and_kbuild_receive_matching_compression(self):
        for profile, kind, level in [("fast", "zstd", 3), ("balanced", "zstd", 6),
                                     ("compatible", "xz", 3), ("compact", "xz", 6)]:
            result = shell("compiler=clang; build_options; "
                           'printf "%s %s %s %s" "$KDEB_COMPRESS" "$DPKG_DEB_COMPRESSOR_TYPE" "$DPKG_DEB_COMPRESSOR_LEVEL" "$LLVM"',
                           env={"DEB_COMPRESSION": profile})
            self.assertEqual(result.stdout, f"{kind} {kind} {level} 1")

    def test_repeat_measures_a_real_make_object_and_rejects_recompile(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            obj = root / "out"
            (obj / "init").mkdir(parents=True)
            (root / "main.c").write_text("int kernel_fixture(void) {return 0;}\n")
            makefile = root / "Makefile"
            makefile.write_text("all: init/main.o\ninit/main.o: ../main.c\n\t$(CC) -c $< -o $@\n")
            make = ["make", "-s", "-C", str(obj), "-f", str(makefile), "all"]
            subprocess.run(make, check=True)
            report = root / "incremental.json"
            MEASURE["repeat_build"](obj, report, make)
            data = json.loads(report.read_text())
            self.assertEqual((data["reused"], data["changed"], data["sample_unchanged"]), (1, 0, True))
            with self.assertRaisesRegex(ValueError, "recompiled"):
                MEASURE["repeat_build"](obj, report, [*make, "-B"])
            self.assertEqual(json.loads(report.read_text())["changed"], 1)

    def test_verified_source_output_follows_signature_and_kernelversion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "scripts").mkdir()
            verify = root / "scripts/verified-source.sh"
            verify.write_text('test "$VERIFY_FIXTURE" = ok || exit 17\nprintf "kernelversion:\\n\\t@echo 7.3.6\\n" > "$3/linux/Makefile"\n')
            for step, version, expected in [("bad", "7.3.6", False), ("ok", "7.3.5", False), ("ok", "7.3.6", True)]:
                with tempfile.TemporaryDirectory() as work:
                    out = Path(work) / "out"
                    result = shell('work=$1; repo=$2; version=$3; source=https://example.invalid/fixture; '
                                   'if verify_source; then exit 0; else exit "$?"; fi',
                                   work, tmp, version, env={"VERIFY_FIXTURE": step, "GITHUB_OUTPUT": str(out)}, check=False)
                    self.assertEqual(result.returncode == 0, expected)
                    self.assertEqual(out.read_text() if out.exists() else "", "verified_source=true\n" if expected else "")
