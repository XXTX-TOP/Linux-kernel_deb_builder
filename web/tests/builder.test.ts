import { describe, expect, it } from 'vitest'
import { buildErrors, buildQuery, defaults, issueUrl, readBuild } from '../src/builder'

describe('web build requests', () => {
  it('defaults to the newest stable release on both architectures', () => {
    expect(readBuild({})).toEqual(defaults)
    const query = buildQuery(defaults)
    expect(query.channel).toBe('stable')
    expect(query.arch).toBe('all')
    expect(query).not.toHaveProperty('version')
    expect(query).not.toHaveProperty('lts_series')
  })

  it('round trips exact and LTS settings into their GitHub Issue Form IDs', () => {
    const cases = [
      { ...defaults, channel: 'exact', version: '6.12.30', arch: 'arm64', profile: 'minimal', compiler: 'clang', cache: 'false' },
      { ...defaults, channel: 'longterm', lts_series: '6.12' },
    ]
    for (const form of cases) {
      const share = buildQuery(form)
      expect(readBuild(share)).toEqual(form)
      const url = new URL(issueUrl('https://github.com/owner/repo/', form))
      expect(url.pathname).toBe('/owner/repo/issues/new')
      expect(Object.fromEntries(url.searchParams)).toEqual({ template: 'kernel-build.yml', ...share })
    }
  })

  it('rejects wrong channels, extra version components and repeated parameters', () => {
    for (const query of [
      { channel: 'exact' }, { channel: 'exact', version: '6.12-rc1' }, { channel: 'exact', version: '2.6.30' },
      { channel: 'exact', version: '6.12.30\n' }, { version: '6.12' },
      { channel: 'longterm', lts_series: '6.012' }, { channel: 'stable', lts_series: '6.12' },
      { compiler: 'bash' }, { arch: ['arm64', 'amd64'] }, { cache: 'on' },
    ]) {
      const form = readBuild(query)
      expect(Object.keys(buildErrors(form)).length).toBeGreaterThan(0)
      expect(() => buildQuery(form)).toThrow()
    }
  })

  it('never forwards permissions, verification toggles or external destinations', () => {
    const params = buildQuery(readBuild({ source: 'https://example.com/', boot_test: 'false',
      publish: 'true', verify: 'false' }))
    expect(params).toEqual(buildQuery(defaults))
  })
})
