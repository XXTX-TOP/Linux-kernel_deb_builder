"""Exercise architecture-specific maintenance dispatch against a simulated Actions catalog."""
import json
import os
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import validated_artifacts as artifacts  # noqa: E402


class MaintenanceTracksTests(unittest.TestCase):
    def run_tracks(self, tracks, runs=()):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp, "output")
            env = dict(GITHUB_OUTPUT=str(output), GITHUB_REF_NAME="triple", GITHUB_REPOSITORY="org/kernel",
                       GITHUB_SHA="a"*40, TRACKS=json.dumps(tracks))
            with patch.dict(os.environ, env), patch.object(artifacts, "pages", return_value=runs) as api, \
                    patch.object(artifacts.RunIndex, "fetch") as fetch, patch.object(subprocess, "check_output") as version:
                version.side_effect = lambda command, **kw: "7.4-rc5" if command[-1] == "mainline" else "6.18.66"
                def select(arch, profile, selected):
                    if arch != "amd64" or selected != "7.4-rc5":
                        raise artifacts.NoArtifact("No native tested artifact")
                fetch.return_value.select.side_effect = select
                runpy.run_path(str(SCRIPTS / "maintenance-tracks.py"))
                values = dict(line.split("=", 1) for line in output.read_text().splitlines())
                return json.loads(values["matrix"])["include"], values["build"], api.call_count, fetch.call_count

    def test_reuse_is_native_to_the_exact_architecture_and_commit(self):
        native = dict(path=".github/workflows/build.yml", event="schedule", head_sha="a"*40, id=17,
                      head_repository={"id": 123}, repository={"id": 123})
        rows = [dict(native, id=18, head_repository={"id": 234}), dict(native, id=20, event="pull_request"),
                dict(native, id=21, head_sha="b"*40), native]
        jobs, build, apis, indexes = self.run_tracks(["mainline", "6.18", "mainline"], rows)
        self.assertEqual([(row["channel"], row["series"], row["arch"]) for row in jobs], [
            ("mainline", "", "arm64"), ("longterm", "6.18", "amd64"), ("longterm", "6.18", "arm64")])
        self.assertEqual((build, apis, indexes), ("true", 1, 1))

    def test_invalid_or_empty_configuration_never_fetches_the_index(self):
        self.assertEqual(self.run_tracks([]), ([], "false", 0, 0))
        for tracks in (["bad"], ["mainline"] * 9, {}, [42]):
            with self.assertRaises(SystemExit):
                self.run_tracks(tracks)
