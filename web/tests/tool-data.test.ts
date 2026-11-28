import { describe, expect, it } from 'vitest'
import { compareConfig, manifestDigest, parseConfig, sha256 } from '../src/views/tool-data'
import { fingerprint, installCommands } from '../src/views/install-commands'
import type { Release } from '../src/state'

describe('local configuration explorer', () => {
  it('retains local values, disabled options, strings and effective overrides', () => {
    expect(parseConfig('CONFIG_USB=y\r\n# CONFIG_NET is not set\nCONFIG_NAME="a=b"\nCONFIG_USB=m\ncomment'))
      .toEqual({CONFIG_USB: 'm', CONFIG_NET: 'n', CONFIG_NAME: '"a=b"'})
  })
  it('preserves the direction of differences and distinguishes disabled from absent', () => {
    const a = parseConfig('CONFIG_A=y\nCONFIG_B=m\n# CONFIG_C is not set')
    const b = parseConfig('CONFIG_A=y\nCONFIG_B=y\n# CONFIG_D is not set')
    expect(compareConfig(a, b).map(r => [r.key, r.state, r.left, r.right])).toEqual([
      ['CONFIG_A', 'same', 'y', 'y'], ['CONFIG_B', 'changed', 'm', 'y'],
      ['CONFIG_C', 'removed', 'n', undefined], ['CONFIG_D', 'added', undefined, 'n']
    ])
  })
})

describe('local file verification', () => {
  const digest = 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad'
  it('hashes binary file contents in the browser', async () => {
    expect(await sha256(new Blob(['abc']))).toBe(digest)
  })
  it('compares only a unique, exact filename in a GNU manifest', () => {
    const manifest = digest.toUpperCase() + ' *./sample.deb\r\n' + digest + '  longer-sample.deb\n'
    expect(manifestDigest(manifest, 'sample.deb')).toBe(digest)
    expect(manifestDigest(manifest, 'longer')).toBeUndefined()
    expect(manifestDigest(manifest + digest + '  sample.deb', 'sample.deb')).toBeUndefined()
  })
})

describe('release commands', () => {
  const repo = 'https://github.com/XXTX-TOP/Linux-kernel_deb_builder'
  const tag = 'kernel-v7.3.6-r2'
  const asset = (name: string) => ({ name, arch: 'amd64', downloads: 0, size: 100, url: repo + '/releases/download/' + tag + '/' + name })
  const r: Release = {tag, version: '7.3.6', revision: 2, published_at: '', url: '', assets: [
    'InRelease','Packages.gz','SHA256SUMS','SHA256SUMS.sig',
    'linux-image-7.3.6-test_7.3.6-1_amd64.deb','linux-headers-7.3.6-test_7.3.6-1_amd64.deb'
  ].map(asset)}
  it('distinguishes the rolling APT repository from immutable pinned metapackages', () => {
    expect(installCommands('apt','arm64',r,true,repo)).toContain('releases/latest/download/')
    const pinned = installCommands('apt','amd64',r,false,repo)
    expect(pinned).toContain('apt install linux-xxtxtop-desktop=7.3.6-2')
    expect(pinned).toContain(fingerprint)
    expect(fingerprint).toHaveLength(40)
  })
  it('keeps matching image and headers with an earlier revision and checks signature before installation', () => {
    const cmd = installCommands('deb','amd64',r,false,repo)
    expect(cmd).toContain('gpgv --keyring')
    expect(cmd).toContain("sudo apt install './linux-image-7.3.6-test_7.3.6-1_amd64.deb'")
    expect(cmd.indexOf('gpgv --keyring')).toBeLessThan(cmd.indexOf('sudo apt install'))
    expect(installCommands('deb','arm64',r,false,repo)).toBe('')
  })
  it('refuses ambiguous images, mismatched headers and unexpected asset URLs', () => {
    const generate = (assets: Release['assets']) => installCommands('deb','amd64',{...r,assets},false,repo)
    expect(generate([...r.assets,asset('linux-image-7.3.6-other_7.3.6-2_amd64.deb')])).toBe('')
    expect(generate(r.assets.map(a => a.name.startsWith('linux-headers') ? asset(a.name.replace('-1_', '-2_')) : a))).toBe('')
    expect(generate(r.assets.map(a => ({...a,url: 'https://example.com/' + a.name})))).toBe('')
    expect(installCommands('apt','amd64',{...r,version:'$(other)'},false,repo)).toBe('')
  })
})
