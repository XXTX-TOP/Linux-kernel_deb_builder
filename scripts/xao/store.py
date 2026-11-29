"""Serialize XAO decisions in a data-only orphan branch using fast-forward Git refs."""
import base64
import json
from github_api import repo

BRANCH = 'xao-state'


class Queue:
    def __init__(self):
        refs = repo('/git/matching-refs/heads/' + BRANCH)
        ref = next((r for r in refs if r['ref'] == 'refs/heads/' + BRANCH), None)
        self.head = ref['object']['sha'] if ref else None
        self.rows = {}
        if self.head:
            blob = repo('/contents/queue.json?ref=' + self.head)
            if blob.get('encoding') != 'base64':
                blob = repo('/git/blobs/' + blob['sha'])
            self.rows = json.loads(base64.b64decode(blob['content']))['requests']

    def save(self, action):
        contents = json.dumps(dict(schema_version=1, requests=self.rows), sort_keys=True, indent=2) + '\n'
        tree = repo('/git/trees', {'tree': [dict(path='queue.json', mode='100644', type='blob', content=contents)]})
        commit = repo('/git/commits', dict(message='chore(xao): ' + action, tree=tree['sha'],
                                           parents=[self.head] if self.head else []))
        if self.head:
            repo('/git/refs/heads/' + BRANCH, dict(sha=commit['sha'], force=False), method='PATCH')
        else:
            repo('/git/refs', dict(ref='refs/heads/' + BRANCH, sha=commit['sha']))
        self.head = commit['sha']
