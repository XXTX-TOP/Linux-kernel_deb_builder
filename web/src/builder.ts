export const choices = {
  channel: ['stable', 'longterm', 'mainline', 'exact'],
  arch: ['all', 'amd64', 'arm64'],
  profile: ['generic', 'balanced', 'minimal'],
  compiler: ['gcc', 'clang', 'kernel-clang'],
  cache: ['true', 'false'],
} as const

export const defaults = {
  channel: 'stable', version: '', lts_series: '', arch: 'all',
  profile: 'generic', compiler: 'gcc', cache: 'true',
}
export type BuildForm = typeof defaults
type Field = keyof BuildForm
type Query = Record<string, string | null | (string | null)[] | undefined>
type Issue = 'choice' | 'exact' | 'versionChannel' | 'series' | 'seriesChannel'

const fields = Object.keys(defaults) as Field[]
const seriesPattern = /^[1-9]\d*\.(?:0|[1-9]\d*)$/
const finalPattern = /^([1-9]\d*)\.(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*))?$/

export function readBuild(query: Query): BuildForm {
  const form = { ...defaults }
  for (const key of fields) {
    const raw = query[key]
    if (raw !== undefined) {
      // A repeated key is ambiguous and will fail validation.
      form[key] = Array.isArray(raw) ? raw.join(',') : raw ?? ''
    }
  }
  return form
}

export function buildErrors(form: BuildForm): Partial<Record<Field, Issue>> {
  const errors: Partial<Record<Field, Issue>> = {}
  for (const [key, allowed] of Object.entries(choices)) {
    const field = key as keyof typeof choices
    if (!(allowed as readonly string[]).includes(form[field])) errors[field] = 'choice'
  }
  if (form.channel === 'exact') {
    const match = finalPattern.exec(form.version)
    if (!match || match[0] !== form.version || Number(match[1]) < 3) errors.version = 'exact'
  } else if (form.version) errors.version = 'versionChannel'
  if (form.lts_series) {
    if (form.channel !== 'longterm') errors.lts_series = 'seriesChannel'
    else if (seriesPattern.exec(form.lts_series)?.[0] !== form.lts_series) errors.lts_series = 'series'
  }
  return errors
}

export function buildQuery(form: BuildForm): Record<string, string> {
  if (Object.keys(buildErrors(form)).length) throw new Error('Invalid build parameters')
  const params: Record<string, string> = {}
  for (const key of fields) {
    if (form[key] !== '') params[key] = form[key]
  }
  return params
}

export function issueUrl(repository: string, form: BuildForm): string {
  const url = new URL(repository.replace(/\/$/, '') + '/issues/new')
  url.search = new URLSearchParams({ template: 'kernel-build.yml', ...buildQuery(form) }).toString()
  return url.href
}
