"""Check candidate reservations on a moving default branch without writing to GitHub."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SHA = 'a' * 40
NEWER = 'b' * 40
TAG = 'kernel-v7.3.6-r12'


class ReserveCandidateTests(unittest.TestCase):
    def reserve(self, *, tag='', head=SHA, event='push', race=False, denied=False, scheduled=False):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            gh = work / 'gh'
            gh.write_text("""#!/bin/sh
case "$*" in
 *matching-refs*) cat "$FIXTURE/refs";;
 *ref/heads*) cat "$FIXTURE/head";;
 *commits/*) cat "$FIXTURE/tag";;
 *'--method POST'*)
    touch "$FIXTURE/post"
    if [ "$RACE" = yes ]; then echo "$ADVANCED" > "$FIXTURE/head"; exit 1; fi
    [ "$DENIED" != yes ] || exit 1
    echo "$GITHUB_SHA" > "$FIXTURE/tag";;
 *) exit 8;;
esac
""")
            gh.chmod(0o755)
            (work / 'head').write_text(head)
            (work / 'refs').write_text(json.dumps([dict(ref=f'refs/tags/{TAG}')] if tag else []))
            (work / 'tag').write_text(tag)
            env = dict(os.environ, FIXTURE=tmp, PATH=f"{tmp}:{os.environ['PATH']}", GITHUB_SHA=SHA,
                       GITHUB_RUN_NUMBER='12', GITHUB_REPOSITORY='test/repo', GITHUB_EVENT_NAME=event,
                       GITHUB_OUTPUT=str(work / 'out'), GITHUB_STEP_SUMMARY=str(work / 'summary'),
                       ADVANCED=NEWER, RACE='yes' if race else 'no', DENIED='yes' if denied else 'no',
                       SCHEDULED_RELEASE='true' if scheduled else 'false')
            result = subprocess.run(['bash', ROOT / 'packaging/reserve-candidate.sh', '7.3.6', 'main'],
                                    env=env, capture_output=True, text=True)
            return result.returncode, (work / 'out').read_text() if (work / 'out').exists() else '', (work / 'post').exists()

    def test_current_head_reserves_and_existing_tag_survives_branch_update(self):
        self.assertEqual(self.reserve(), (0, 'reserved=true\n', True))
        self.assertEqual(self.reserve(tag=SHA, head=NEWER), (0, 'reserved=true\n', False))

    def test_superseded_automatic_build_remains_valid_with_or_without_post_race(self):
        self.assertEqual(self.reserve(head=NEWER), (0, 'reserved=false\n', False))
        self.assertEqual(self.reserve(race=True), (0, 'reserved=false\n', True))

    def test_requested_release_api_failure_and_conflicting_refs_remain_failures(self):
        self.assertEqual(self.reserve(event='workflow_dispatch', head=NEWER), (1, 'reserved=false\n', False))
        self.assertNotEqual(self.reserve(denied=True)[0], 0)
        self.assertNotEqual(self.reserve(tag=NEWER)[0], 0)

    def test_xao_superseded_candidate_skips_build_and_keeps_an_existing_reservation(self):
        self.assertEqual(self.reserve(event='workflow_dispatch', scheduled=True, race=True),
                         (0, 'superseded=true\nreserved=false\n', True))
        self.assertEqual(self.reserve(tag=SHA, head=NEWER, scheduled=True), (0, 'reserved=true\n', False))
