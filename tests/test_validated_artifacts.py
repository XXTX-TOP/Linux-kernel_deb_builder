import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    from validated_artifacts import RunIndex, NoArtifact


def data(arch, attempt, *, status="success", old=False, receipt=True):
    day = f"2026-11-{attempt:02d}T15:"
    ident = (1000 if arch == "amd64" else 2000) + attempt
    name = f"linux-7.3.6-{arch}-minimal" + (f"-attempt-{attempt}" if attempt > 1 and not old else "")
    digest = "sha256:" + "a" * 64
    a = dict(id=ident, name=name, expired=False, created_at=day+"10:00Z", digest=digest)
    j = dict(id=ident+100, run_attempt=attempt, head_sha="b"*40, name=f"kernel / Validate 7.3.6 · {arch}",
             labels=["ubuntu-24.04" + ("-arm" if arch == "arm64" else "")], conclusion=status,
             started_at=day+"01:00Z", completed_at=day+"15:00Z")
    rows, proofs = [a], {}
    if receipt:
        r = dict(a, id=ident+200, name=f"provenance-{arch}-minimal-42-{attempt}")
        rows.append(r)
        proofs[r["id"]] = dict(schema_version=1, repository="o/r", run_id=42, run_attempt=attempt, run_commit="b"*40,
                               arch=arch, profile="minimal", version="7.3.6", jobs={"validate":{"id":j["id"],"attempt":attempt}},
                               artifacts={"validated":{"id":a["id"],"name":name,"digest":digest}})
    return rows, j, proofs


def index(*samples, ceiling=10):
    rows, jobs, proofs = [], [], {}
    for artifacts, job, evidence in samples:
        rows.extend(artifacts)
        jobs.append(job)
        proofs.update(evidence)
    return RunIndex("o/r",42,"b"*40,ceiling,list(reversed(rows)),jobs,lambda repo,row: proofs[row["id"]])


class NativeSelectionTests(unittest.TestCase):
    def test_partial_retry_defaults_to_independent_latest_successful_jobs(self):
        idx = index(data("amd64", 1),data("arm64", 1),data("arm64", 2),data("amd64", 3,status="failure"),
                    data("arm64", 10), data("amd64", 4))
        self.assertEqual(idx.select("arm64","minimal")["id"], 2010)
        self.assertEqual(idx.select("amd64","minimal")["id"], 1004)
        idx.max_attempt = 3
        self.assertEqual(idx.select("arm64","minimal")["id"], 2002)
        self.assertEqual(idx.select("amd64","minimal")["id"], 1001)

    def test_github_reuses_job_times_with_a_new_id_for_the_unchanged_matrix_member(self):
        original = data("amd64", 1)
        idx = index(original, data("arm64", 2))
        idx.jobs.append(dict(original[1], run_attempt=2, id=999))
        self.assertEqual(idx.select("amd64", "minimal")["validation_job_id"], original[1]["id"])
        self.assertEqual(idx.select("arm64", "minimal")["attempt"], 2)

    def test_legacy_overwritten_name_is_bound_to_actual_successful_upload_time(self):
        idx = index(data("arm64",2,old=True,receipt=False))
        self.assertEqual(idx.select("arm64","minimal")["attempt"], 2)
        idx.jobs[0]["conclusion"] = "failure"
        idx.jobs.append(data("arm64",1)[1])
        with self.assertRaises(NoArtifact):
            idx.select("arm64","minimal")

    def test_explicit_attempt_requires_exact_receipt_and_verification_job(self):
        without = index(data("amd64",2,receipt=False))
        with self.assertRaisesRegex(ValueError,"receipt"):
            without.select("amd64","minimal")
        sample = data("amd64",2)
        for key, value in (("id",9),("digest","sha256:"+"0"*64),("name","old")):
            tampered = copy.deepcopy(sample)
            next(iter(tampered[2].values()))["artifacts"]["validated"][key] = value
            with self.assertRaisesRegex(ValueError,"bind"):
                index(tampered).select("amd64","minimal")

    def test_ambiguous_latest_uploads_and_invalid_origin_are_rejected(self):
        sample = data("arm64",2)
        sample[0].append(dict(sample[0][0],id=90001))
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            index(sample).select("arm64","minimal")
        sample=data("arm64",2)
        sample[0][0]["workflow_run"]=dict(id=42,head_sha="b"*40,repository_id=7,head_repository_id=8)
        with self.assertRaisesRegex(ValueError,"origin"):
            index(sample).select("arm64","minimal")

    def test_cli_reads_paginated_api_validates_exact_receipt_then_unpacks_selected_digest(self):
        from contextlib import redirect_stdout
        import hashlib
        import io
        import json
        import os
        import subprocess
        import tempfile
        import zipfile
        import validated_artifacts as module

        rows, job, proofs = data("arm64", 2)
        package, receipt = rows
        def encoded(names):
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, "w") as z:
                for name in names:
                    z.writestr(name, json.dumps(proofs[receipt["id"]]))
            return stream.getvalue()
        zip_bytes = encoded(["build-provenance.json"])
        receipt.update(size_in_bytes=len(zip_bytes), digest="sha256:" + hashlib.sha256(zip_bytes).hexdigest())
        repo = dict(full_name="o/r", id=26)
        run = dict(id=42, repository=repo, head_repository=repo, head_sha=job["head_sha"], run_attempt=3)
        def api(cmd, **kwargs):
            url = cmd[-1]
            if url.endswith("artifacts?per_page=100"):
                return json.dumps([{"artifacts": rows}]).encode()
            if url.endswith("jobs?filter=all&per_page=100"):
                return json.dumps([{"jobs": [job]}]).encode()
            if url.endswith("/zip"):
                return zip_bytes
            return json.dumps(run).encode()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, GITHUB_REPOSITORY="o/r"), \
                patch.object(subprocess, "check_output", side_effect=api), patch.object(subprocess, "run") as unzip:
            args = ["validated_artifacts.py", "--run-id", "42", "--sha", job["head_sha"], "--attempt", "2",
                    "--version", "7.3.6", "--arch", "arm64", "--profile", "minimal", "--unpack", tmp]
            with patch.object(sys, "argv", args), redirect_stdout(io.StringIO()) as stream:
                module.main()
            selected = json.loads(stream.getvalue())
            self.assertEqual((package["id"], 2, job["id"]), (selected["id"], selected["attempt"], selected["validation_job_id"]))
            self.assertEqual(["unzip", str(package["id"]), package["digest"], Path(tmp)], unzip.call_args.args[0][-4:])
            with self.assertRaisesRegex(ValueError, "attempt ceiling"):
                module.RunIndex.fetch("o/r", 42, job["head_sha"], 4)
            run["head_repository"] = dict(repo, id=33)
            with self.assertRaisesRegex(ValueError, "repository or commit"):
                module.RunIndex.fetch("o/r", 42)
            zip_bytes = encoded(["other.json"])
            with self.assertRaisesRegex(ValueError, "artifact digest"):
                module.receipt_json("o/r", receipt)
            receipt.update(size_in_bytes=len(zip_bytes), digest="sha256:" + hashlib.sha256(zip_bytes).hexdigest())
            with self.assertRaisesRegex(ValueError, "receipt ZIP"):
                module.receipt_json("o/r", receipt)
