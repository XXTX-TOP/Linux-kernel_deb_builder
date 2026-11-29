"""Write signed Release snapshots as a failover mirror list for native APT."""
import re


def mirror_list(repository, releases):
    if not re.fullmatch(r'[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+', repository):
        raise ValueError('Invalid repository')
    verified = [r for r in releases if r.get('signature_verified') and
                re.fullmatch(r'kernel-v[0-9]+\.[0-9]+(?:\.[0-9]+)?-r[1-9][0-9]*', r['tag'])]
    latest = [r for r in verified if r.get('latest')]
    if not verified:
        return ''
    if len(latest) != 1:
        raise ValueError('Missing verified current release')
    rows = [latest[0]] + [r for r in verified if not r.get('latest')]
    base = 'https://github.com/'+repository+'/releases/download/'
    return ''.join(f"{base}{r['tag']}/\tpriority:{i}" + (' type:deb' if i>1 else '') + '\n' for i,r in enumerate(rows,1))
