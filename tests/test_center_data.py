import hashlib
import io
import json
import runpy
import sys
from unittest.mock import patch
import unittest
import zipfile
from datetime import date, timedelta
from pathlib import Path


RECORDS = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/center_records.py"))


class CenterTests(unittest.TestCase):
    def test_export_reads_next_page_only_when_github_advertises_one(self):
        scripts = Path(__file__).resolve().parents[1] / 'scripts'
        with patch.object(sys, 'path', [str(scripts), *sys.path]):
            api = runpy.run_path(str(scripts/'center-data.py'))['gh_api']
        with patch.dict(api.__globals__, get_page=unittest.mock.Mock(side_effect=[({'items':[1]}, True), ({'items':[2]}, False)])):
            self.assertEqual(api('repos/a/b/actions/artifacts?per_page=100', pages=True), [{'items':[1]}, {'items':[2]}])
            self.assertEqual(api.__globals__['get_page'].call_args.args[0], 'repos/a/b/actions/artifacts?per_page=100&page=2')

    def test_compilation_uses_verified_debs_and_cacheable_calls(self):
        info = dict(version="7.3.6", kernelrelease="7.3.6-arm64", deb_version="7.3.6-2", arch="arm64",
                    profile="minimal", parallel_jobs=4, compile_seconds=30)
        archive = io.BytesIO()
        manifest = []
        with zipfile.ZipFile(archive, "w") as z:
            for kind, filename in RECORDS["kernel_debs"](info).items():
                blob = kind.encode()
                z.writestr(filename, blob)
                manifest.append(f"{hashlib.sha256(blob).hexdigest()}  {filename}")
        sizes = RECORDS["archived_deb_sizes"](archive, info, manifest)
        ccache = "Cacheable calls: 2 / 4 (50%)\n  Hits: 1 / 2 (50%)\nLocal storage:\n  Hits: 10 / 20 (50%)\n"
        record = RECORDS["compilation_record"](info, ccache, sizes, "validated_artifact", "evidence")
        self.assertEqual((record["package_bytes"], record["ccache_hit_percent"]), (12, 50.0))
        self.assertEqual((record["compile_seconds"], record["parallel_jobs"]), (30, 4))
        with self.assertRaises(ValueError):
            RECORDS["archived_deb_sizes"](archive, info, [])
        missing = RECORDS["compilation_record"](info, "", {}, "validated_artifact", "evidence")
        self.assertIsNone(missing["ccache_hit_percent"])
        self.assertIsNone(missing["package_bytes"])
        measured = RECORDS["compilation_record"]({**info, "image_bytes": 9, "headers_bytes": 7}, "", {}, "signed_release", "url")
        self.assertEqual(measured["package_bytes"], 16)

    def test_job_metadata_counts_compile_only_and_keeps_cancelled_jobs_separate(self):
        job = {
            "name": "kernel / Compile 7.3.6 · arm64", "html_url": "https://github.com/o/r/actions/runs/3/job/4",
            "status": "completed", "conclusion": "failure", "runner_name": "native-arm",
            "labels": ["ubuntu-24.04-arm"], "started_at": "2026-11-28T03:00:10Z",
            "completed_at": "2026-11-28T03:01:00Z", "steps": [
                {"name": "Checkout", "conclusion": "success"}, {"name": "Compile", "conclusion": "failure"}],
        }
        record = RECORDS["job_record"](job)
        self.assertEqual(record["failed_step"], "Compile")
        self.assertEqual(record["runner_name"], "native-arm")
        self.assertEqual(record["labels"], ["ubuntu-24.04-arm"])
        self.assertEqual(record["duration_seconds"], 50)
        self.assertEqual(record["url"], record["log_url"])
        queued = RECORDS["job_record"]({**job, "status": "queued", "conclusion": None, "steps": []})
        self.assertIsNone(queued["duration_seconds"])
        self.assertIsNone(queued["failed_step"])
        records = [record, {**record, "name": "kernel / Validate 7.3.6 · arm64"},
                   {**record, "name": "Build Linux 7.3.6 (amd64)", "conclusion": "cancelled"}, queued]
        rows = {row["arch"]: row for row in RECORDS["arch_statistics"]([{"jobs": records}])}
        self.assertEqual((rows["arm64"]["jobs"], rows["arm64"]["failed"], rows["arm64"]["in_progress"]), (2, 1, 1))
        self.assertEqual(rows["arm64"]["median_seconds"], 50)
        self.assertEqual((rows["amd64"]["jobs"], rows["amd64"]["failed"], rows["amd64"]["cancelled"]), (1, 0, 1))

    def test_history_retains_only_this_project_and_observed_days_in_last_ninety_days(self):
        today = date(2026, 11, 28)
        def stamp(offset):
            return (today + timedelta(days=offset)).isoformat()
        previous = {"source": "repo", "generated_at": stamp(-1) + "T23:55:00Z", "items": [{
            "downloads": 51, "download_history": [{"date": stamp(i), "downloads": n}
                                                  for i, n in [(-90, 3), (-88, 8), (-1, 42), (0, 70), (1, 90)]] +
            [{"date": "2026-02-30", "downloads": 0}, {"date": stamp(-4), "downloads": True}]}]}
        extract = RECORDS["download_history"]
        self.assertEqual(extract(previous, "repo", today, 73), [
            {"date": stamp(-88), "downloads": 8}, {"date": stamp(-1), "downloads": 51},
            {"date": stamp(0), "downloads": 73}])
        self.assertEqual(extract(previous, "another/repo", today, 3), [{"date": stamp(0), "downloads": 3}])
        self.assertEqual(extract(None, "repo", today, 0), [{"date": stamp(0), "downloads": 0}])

    def test_config_distinguishes_explicitly_disabled_and_absent(self):
        result = RECORDS["config_values"]("CONFIG_A=y\nCONFIG_B=m\n# CONFIG_C is not set\n# Other\n")
        self.assertEqual(result, {"CONFIG_A": "y", "CONFIG_B": "m", "CONFIG_C": "n"})

    def test_releases_exclude_drafts_and_external_asset_urls(self):
        repo = "https://github.com/o/r"
        tag = "kernel-v7.3.6-r10"
        asset = {"name": "pkg_amd64.deb", "download_count": 2, "state": "uploaded", "size": 9}
        asset["browser_download_url"] = f"{repo}/releases/download/{tag}/pkg_amd64.deb"
        row = {"tag_name": tag, "draft": False, "prerelease": False, "published_at": "2026-11-01",
               "assets": [asset, {**asset, "browser_download_url": "https://elsewhere.invalid/file"}]}
        releases = RECORDS["release_rows"](repo, [row, {**row, "draft": True}])
        self.assertEqual([a["arch"] for r in releases for a in r["assets"]], ["amd64"])

    def test_real_success_line_required_for_each_distro(self):
        digest = "a" * 64
        log = (f"Testing debian:trixie-slim (sha256:{digest}) on arm64\n"
               "Install, initramfs, external module and purge passed: linux-image-7.3.6 7.3.6-1 (arm64)\n"
               f"Testing ubuntu:24.04 (sha256:{digest}) on arm64\ninstallation failed\n"
               "Install, initramfs, external module and purge passed: linux-image-7.3.6 7.3.5-1 (arm64)\n")
        rows = RECORDS["compatibility_rows"](log, "7.3.6", "arm64", "generic", "validated_artifact", "evidence")
        self.assertEqual([row["distribution"] for row in rows], ["debian:trixie-slim"])

    def test_validate_small_build_records(self):
        blob = b"CONFIG_SMP=y\n"
        manifest = f"{hashlib.sha256(blob).hexdigest()}  kernel.config\n".encode()
        RECORDS["validate_bundle"]({"SHA256SUMS": manifest, "kernel.config": blob})
        with self.assertRaises(ValueError):
            RECORDS["validate_bundle"]({"SHA256SUMS": manifest, "kernel.config": b"changed"})

    def test_benchmark_reports_only_complete_measured_pairs(self):
        files = {f"{side}.json": json.dumps({"arch": "arm64", "deb_version": side, "kernelrelease": side}).encode()
                 for side in ("baseline", "candidate")}
        out = io.StringIO()
        out.write("sample,variant,release,boot_ns,getpid_ns,pipe_ns\n")
        for r in range(6):
            for side, n in (("baseline", 10), ("candidate", 20)):
                timing = n if r else 500
                out.write(f"{r},{side},{side},{timing},{timing},{timing}\n")
        files["samples.csv"] = out.getvalue().encode()
        result = RECORDS["benchmark_row"](files, "arm64", 53, "evidence")
        self.assertEqual(result["metrics"][0]["change_pct"], 100.0)
        files["samples.csv"] += b"2,baseline,baseline,10,10,10\n"
        with self.assertRaises(ValueError):
            RECORDS["benchmark_row"](files, "arm64", 53, "evidence")


class FinishedJobSnapshot(unittest.TestCase):
    def test_explicit_source_and_attempt_match_required_and_signing_uses_fresh_api(self):
        scripts = Path(__file__).resolve().parents[1]/'scripts'
        with patch.object(sys, 'path', [str(scripts), *sys.path]):
            project = runpy.run_path(str(scripts/'center-data.py'))['cached_jobs']
        url = 'https://github.com/o/r/actions/runs/9'
        job = dict(id=3,status='completed',url=url+'/job/3',log_url=url+'/job/3')
        run = dict(id=9,path='.github/workflows/kernel-kunit.yml',run_attempt=1,head_sha='a'*40,
                   updated_at='now',html_url=url,conclusion='success',status='completed')
        saved = dict(id=9,attempt=1,sha='a'*40,updated_at='now',url=url,conclusion='success',jobs=[job])
        self.assertEqual(project(run,saved),[job])
        for changes in [dict(run_attempt=2),dict(path='.github/workflows/build.yml'),dict(status='in_progress')]:
            self.assertIsNone(project(dict(run,**changes),saved))
        self.assertIsNone(project(run,dict(saved,jobs=[dict(job,url='https://example.org')])))
