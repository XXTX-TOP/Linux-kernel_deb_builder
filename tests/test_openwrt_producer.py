import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / "openwrt/producer-records.py"
SPEC = importlib.util.spec_from_file_location("openwrt_producer", PATH)
producer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(producer)


class Producer(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 40
        self.run = {
            "id": 10,
            "workflow_id": 8,
            "path": ".github/workflows/openwrt-build.yml",
            "repository": {"id": 1},
            "head_repository": {"id": 1},
            "head_branch": "main",
            "event": "workflow_dispatch",
            "status": "completed",
            "conclusion": "success",
            "head_sha": self.sha,
        }
        self.rows = [
            dict(
                name=name,
                expired=False,
                id=i,
                size_in_bytes=32,
                digest="sha256:" + "c" * 64,
                workflow_run={"id": 10, "head_sha": self.sha, "repository_id": 1, "head_repository_id": 1},
            )
            for i, name in enumerate(["openwrt-firmware", "lab-report-openwrt"], 1)
        ]

    def select(self):
        responses = [{"id": 1, "default_branch": "main"}, {"id": 8}, self.run, {"artifacts": self.rows}]
        with patch.object(producer, "api", side_effect=responses):
            return producer.select("example/repo", 10)

    def test_same_run_digests_and_default_branch(self):
        self.assertEqual(self.select()["artifacts"]["lab"]["id"], 2)
        self.run["head_repository"] = {"id": 99}
        with self.assertRaisesRegex(ValueError, "successful native"):
            self.select()

    def test_rejects_duplicate_or_foreign_artifacts(self):
        self.rows[0]["workflow_run"]["head_sha"] = "b" * 40
        with self.assertRaisesRegex(ValueError, "untrusted"):
            self.select()
        self.rows[0]["workflow_run"]["head_sha"] = self.sha
        for field in ("repository_id", "head_repository_id"):
            with self.subTest(field=field):
                self.rows[0]["workflow_run"][field] = 99
                with self.assertRaisesRegex(ValueError, "untrusted"):
                    self.select()
                self.rows[0]["workflow_run"][field] = 1
        self.rows.append(self.rows[0])
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.select()
