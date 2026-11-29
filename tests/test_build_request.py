import copy
import runpy
import unittest
from pathlib import Path

tool = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/build-request.py"))
body = "### Architecture\r\n\r\namd64\r\n\r\n### Profile\n\ngeneric\n\n### Channel\n\nstable"
issue = {"number": 15, "state": "open", "body": body}

def build_form(channel="stable", version="_No response_", series="_No response_",
               arch="all", profile="generic", compiler="gcc", cache="true"):
    fields = {"Channel": channel, "Version": version, "LTS series": series, "Architecture": arch,
              "Profile": profile, "Compiler": compiler, "Cache": cache}
    return "\n\n".join(f"### {name}\n\n{value}" for name, value in fields.items())


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.event = {"action": "created", "issue": copy.deepcopy(issue),
                      "comment": {"body": "/xkernel approve"}}

    def test_approved_typed_fields(self):
        for role in ("admin", "maintain", "write"):
            values = tool["approved"](self.event, issue, role)
            self.assertEqual(values, dict(architecture="amd64", profile="generic", channel="stable",
                                          version="", lts_series="", compiler="gcc", cache="true"))

    def test_prefilled_exact_and_lts(self):
        exact = build_form("exact", version="6.12.30", arch="arm64", profile="minimal",
                           compiler="clang", cache="false")
        self.assertEqual(tool["inputs"](exact), dict(channel="exact", version="6.12.30", lts_series="",
                         architecture="arm64", profile="minimal", compiler="clang", cache="false"))
        self.assertEqual(tool["inputs"](build_form("longterm", series="6.12"))["lts_series"], "6.12")
        self.assertEqual(tool["inputs"](build_form("longterm"))["lts_series"], "")
        # Optional Issue Form values may be rendered as empty or omitted.
        for blank in ("", "### Version\n\n"):
            body = build_form().replace("### Version\n\n_No response_\n\n", blank)
            self.assertEqual(tool["inputs"](body)["version"], "")

    def test_signed_pgo_toolchain_remains_an_explicit_choice(self):
        self.assertEqual(tool["inputs"](build_form(compiler="kernel-clang"))["compiler"], "kernel-clang")
        self.assertEqual(tool["inputs"](build_form())["compiler"], "gcc")

    def test_checked_pins_and_closed_parameters(self):
        for fields in ({"channel": "exact"}, {"version": "6.12.30"}, {"channel": "exact", "version": "6.12-rc1"},
                       {"series": "6.12"}, {"channel": "longterm", "series": "6.12.30"},
                       {"compiler": "clang\nboot_test=false"}, {"cache": "1"}, {"arch": "i386"},
                       {"profile": "../config"}, {"channel": "mainline", "version": "7.4-rc4"}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                tool["inputs"](build_form(**fields))
        for key in ("Source URL", "QEMU", "Publish"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                tool["inputs"](build_form() + f"\n\n### {key}\n\nfalse")

    def test_changed_extended_option_needs_new_approval(self):
        event = dict(self.event, issue=dict(issue, body=build_form()))
        with self.assertRaises(ValueError):
            tool["approved"](event, dict(issue, body=build_form(compiler="clang")), "write")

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
