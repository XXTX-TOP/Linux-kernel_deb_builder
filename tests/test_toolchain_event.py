import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts/xao'))
import schedule  # noqa: E402
import toolchain_event as route  # noqa: E402


class ProducerRouting(unittest.TestCase):
    def setUp(self):
        self.ctx = {"id": 3, "default_branch": "triple"}
        self.run = dict(id=81, run_attempt=1, head_branch="triple", head_sha="a"*40, status="completed",
                        conclusion="success", event="workflow_dispatch", path=".github/workflows/toolchains.yml",
                        repository={"id": 3}, head_repository={"id": 3})

    def artifact(self, name, num=5):
        return dict(name=name, id=num, digest="sha256:"+"b"*64, expired=False, workflow_run=dict(
            id=81, head_sha="a"*40, repository_id=3, head_repository_id=3))

    def test_standard_selects_only_the_actual_native_manifest(self):
        artifacts = [self.artifact(f"toolchain-digest-{cc}-{arch}", i)
                     for i, (cc, arch) in enumerate((c, a) for c in ("gcc","clang") for a in ("amd64","arm64"))]
        jobs = [dict(name="index", conclusion="success")] + [
            dict(name=f"{j} ({arch}, {cc})", conclusion="success") for j in ["build","measure"]
            for arch in ("amd64","arm64") for cc in ("gcc","clang")]
        allrows = route.select(self.run, self.ctx, artifacts, jobs)
        self.assertEqual(len(allrows), 4)
        self.assertEqual(route.select(self.run, self.ctx, artifacts, jobs, "arm64", "gcc"),
                         [r for r in allrows if (r["arch"], r["component"]) == ("arm64", "gcc")])
        for bad in (artifacts[:-1], [*artifacts,artifacts[0]], []):
            with self.assertRaises(ValueError):
                route.select(self.run, self.ctx, bad, jobs)
        with self.assertRaises(ValueError):
            route.select(self.run, self.ctx, artifacts, jobs[:-1])
        artifacts[0]["workflow_run"]["head_repository_id"] = 4
        with self.assertRaises(ValueError):
            route.select(self.run, self.ctx, artifacts, jobs)

    def test_xolt_requires_promotion_and_rejects_comparison_workflows(self):
        self.run["path"] = ".github/workflows/xolt-source.yml"
        art = [self.artifact("lab-report-xolt-source-binutils-amd64")]
        jobs = [dict(name=j, conclusion="success") for j in ("kernel","promote")]
        got = route.select(self.run, self.ctx, art, jobs)
        self.assertEqual((got[0]["family"], got[0]["component"],got[0]["arch"]), ("xolt","binutils","amd64"))
        for changed, sourcejobs in [(dict(path=".github/workflows/xolt-compare.yml"),jobs), ({}, jobs[:1]),
                                    (dict(event="pull_request"), jobs), (dict(head_branch="other"), jobs)]:
            with self.assertRaises(ValueError):
                route.select(dict(self.run, **changed), self.ctx, art, sourcejobs)

    def test_upstream_requires_published_native_manifests_and_both_boot_records(self):
        self.run["path"] = ".github/workflows/xolt-compare.yml"
        arts = [dict(self.artifact(prefix + arch, num), size_in_bytes=12345)
                for num, (prefix, arch) in enumerate((p, a) for p in ("xolt-digest-", "lab-report-xolt-") for a in ("amd64", "arm64"))]
        stage = dict(name="Stage the exact image used for both successful guest boots", conclusion="success")
        jobs = [dict(name=f"compare ({a})", conclusion="success", steps=[stage]) for a in ("amd64", "arm64")]
        with self.assertRaises(ValueError):
            route.select(self.run, self.ctx, arts, jobs)
        jobs.append(dict(name="publish", conclusion="success"))
        rows = route.select(self.run, self.ctx, arts, jobs)
        self.assertEqual({(r["component"],r["family"],r["arch"]) for r in rows},
                         {("clang","upstream","amd64"), ("clang","upstream","arm64")})
        self.assertTrue(all("boot_digest" in r for r in rows))
        with self.assertRaises(ValueError):
            route.select(self.run, self.ctx, arts[:-1], jobs)
        stage["conclusion"] = "skipped"
        with self.assertRaises(ValueError):
            route.select(self.run, self.ctx, arts, jobs)

    def test_queue_inputs_bind_to_producer_attempt_and_record(self):
        rows = [dict(attempt=2, artifact_id=45, artifact_digest='sha256:'+'e'*64)]
        with patch.object(route, "resolve", return_value=rows), patch.object(schedule,"upstream",return_value="7.3.6"):
            result = schedule.task("toolchain-updated", {"run_id":81,"architecture":"arm64"}, self.ctx)
        self.assertEqual(result[0], "toolchain-retest.yml")
        self.assertEqual(result[1],dict(producer_run="81", producer_attempt="2",producer_evidence=route.receipt(rows),architecture="arm64",component="all",version="7.3.6"))
        self.assertEqual(result[3], 1)
        self.assertIn("45@sha256:", result[4])
