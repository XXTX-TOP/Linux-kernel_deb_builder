#!/usr/bin/env bash
# Install from the project repo and the tested distribution's own dependencies.
set -euo pipefail
distro=$1 project_repo=$2
shift 2
options=(-y)
if [[ $distro == openEuler-24.03-LTS-SP3 ]]; then
    options+=(--disablerepo='*' --enablerepo=OS --enablerepo=update "--enablerepo=$project_repo")
    for repo in OS update; do
        # DNF substitutes $basearch inside the container. Keep the image's vendor GPG key.
        path="openEuler-24.03-LTS-SP3/$repo/"'$basearch/'
        options+=("--setopt=$repo.baseurl=https://mirrors.ocf.berkeley.edu/openeuler/$path https://mirrors.xtom.de/openeuler/$path https://repo.openeuler.org/$path"
            "--setopt=$repo.gpgcheck=1" "--setopt=$repo.timeout=20" "--setopt=$repo.minrate=32768"
            "--setopt=$repo.retries=3" "--setopt=$repo.skip_if_unavailable=False")
    done
fi
exec dnf "${options[@]}" "$@"
