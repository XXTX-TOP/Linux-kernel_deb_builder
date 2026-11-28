import type { Release } from '../state'

export const fingerprint = 'F80FA41A60A38A65F3FA5C15E2CA2BED04CC7B7D'

export function installCommands(mode: string, arch: string, release: Release | undefined, rolling: boolean, repo: string) {
  if (mode === 'upgrade') return 'sudo apt update\nxkernel check\nsudo xkernel upgrade\nxkernel status'
  if (mode === 'rollback') return 'xkernel status\nxkernel rollback\nsudo xkernel rollback --apply'
  if (!['amd64', 'arm64'].includes(arch) || !/^https:\/\/github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repo)) return ''
  if (release && (!/^kernel-v\d+\.\d+(?:\.\d+)?-r[1-9]\d*$/.test(release.tag) || release.tag !== `kernel-v${release.version}-r${release.revision}`)) return ''

  const keyUrl = 'https://raw.githubusercontent.com/' + new URL(repo).pathname.slice(1) + '/triple/keys/release.asc'
  const setup = [
    '(', 'set -eu', `test "$(dpkg --print-architecture)" = '${arch}'`,
    'work=$(mktemp -d)', `trap 'rm -rf -- "$work"' EXIT`, 'cd "$work"',
    `curl -fsSL '${keyUrl}' -o release.asc`,
    `fp=$(gpg --batch --with-colons --show-keys release.asc | awk -F: '$1=="pub" {primary=1} $1=="fpr" && primary {print $10; primary=0}')`,
    `test "$fp" = '${fingerprint}'`, 'gpg --batch --dearmor --output xxtx-linux-kernel.gpg release.asc'
  ]
  if (mode === 'apt') {
    if (!rolling && !release) return ''
    if (release && !['InRelease', 'Packages.gz'].every(name => release.assets.some(a => a.name === name))) return ''
    const url = rolling ? repo + '/releases/latest/download/' : repo + '/releases/download/' + release!.tag + '/'
    const pkg = rolling ? 'linux-xxtxtop-desktop' : 'linux-xxtxtop-desktop=' + release!.version + '-' + release!.revision
    return [...setup,
      `curl -fsSL '${url}InRelease' -o InRelease`,
      'gpgv --keyring "$PWD/xxtx-linux-kernel.gpg" InRelease',
      'sudo install -Dm644 xxtx-linux-kernel.gpg /etc/apt/keyrings/xxtx-linux-kernel.gpg',
      `echo 'deb [signed-by=/etc/apt/keyrings/xxtx-linux-kernel.gpg] ${url} ./' | sudo tee /etc/apt/sources.list.d/xxtx-kernel.list`,
      'sudo apt update', 'sudo apt install ' + pkg, ')'].join('\n')
  }
  if (mode !== 'deb' || !release) return ''
  const images = release.assets.filter(asset => asset.name.startsWith('linux-image-' + release.version + '-')
    && asset.name.endsWith('_' + arch + '.deb') && /^[a-zA-Z0-9.+_~-]+$/.test(asset.name))
  if (images.length !== 1) return ''
  const image = images[0]
  const headers = release.assets.find(a => a.name === image.name.replace(/^linux-image-/, 'linux-headers-'))
  const manifest = release.assets.find(a => a.name === 'SHA256SUMS')
  const signature = release.assets.find(a => a.name === 'SHA256SUMS.sig')
  if (!headers || !manifest || !signature) return ''
  const assets = [image, headers, manifest, signature]
  const expected = repo + '/releases/download/' + release.tag + '/'
  if (!assets.every(a => a.url === expected + encodeURIComponent(a.name))) return ''
  return [...setup,
    ...assets.map(a => `curl -fL '${a.url}' -o '${a.name}'`),
    'gpgv --keyring "$PWD/xxtx-linux-kernel.gpg" SHA256SUMS.sig SHA256SUMS',
    ...[image, headers].map(a => `test "$(grep -Fxc -- "$(sha256sum -- '${a.name}')" SHA256SUMS)" = 1`),
    `sudo apt install './${image.name}' './${headers.name}'`, ')'].join('\n')
}
