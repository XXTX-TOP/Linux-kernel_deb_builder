import copy
import runpy
import unittest
from pathlib import Path

tool = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/build-request.py"))
body = "### Architecture\r\n\r\namd64\r\n\r\n### Profile\n\ngeneric\n\n### Channel\n\nstable"
issue = {"number": 15, "state": "open", "body": body}


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.event = {"action": "created", "issue": copy.deepcopy(issue),
                      "comment": {"body": "/xkernel approve"}}

    def test_approved_typed_fields(self):
        for role in ("admin", "maintain", "write"):
            values = tool["approved"](self.event, issue, role)
            self.assertEqual(values, dict(architecture="amd64", profile="generic", channel="stable"))

    def test_label_requires_current_authorization_and_live_label(self):
        event = {"issue": issue, "action": "labeled", "label": {"name": "build-approved"}}
        current = dict(issue, labels=[{"name": "build-approved"}])
        self.assertEqual(tool["approved"](event, current, "maintain")["channel"], "stable")
        for changed, role in [(issue, "admin"), (current, "triage")]:
            with self.assertRaises(ValueError):
                tool["approved"](event, changed, role)
        event["label"]["name"] = "build-other"
        with self.assertRaises(ValueError):
            tool["approved"](event, current, "write")

    def test_roles_pr_closed_and_edits(self):
        for role in ("read", "triage", "none"):
            with self.assertRaises(ValueError):
                tool["approved"](self.event, issue, role)
        for change in ({"pull_request": {}}, {"state": "closed"}, {"body": body.replace("amd64", "all")}):
            with self.assertRaises(ValueError):
                tool["approved"](self.event, dict(issue, **change), "write")

    def test_ambiguous_or_free_form_values_rejected(self):
        for bad in (body + "\n### Channel\nmainline", body.replace("stable", "HEAD"),
                    body.replace("generic", "generic\nother=value"), body.replace("amd64", ""),
                    body.replace("amd64", "${{ github.token }}")):
            with self.assertRaises(ValueError):
                tool["inputs"](bad)
