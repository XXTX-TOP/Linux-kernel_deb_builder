export type ConfigMap = Record<string, string>

export function parseConfig(text: string): ConfigMap {
  const values: ConfigMap = Object.create(null)
  for (const line of text.split(/\r?\n/)) {
    const enabled = /^(CONFIG_[A-Za-z0-9_]+)=(.*)$/.exec(line)
    const disabled = /^# (CONFIG_[A-Za-z0-9_]+) is not set$/.exec(line)
    if (enabled) values[enabled[1]!] = enabled[2]!
    else if (disabled) values[disabled[1]!] = 'n'
  }
  return values
}

export function compareConfig(a: ConfigMap, b: ConfigMap) {
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].sort().map(key => {
    const left = a[key], right = b[key]
    const state: 'same' | 'added' | 'removed' | 'changed' = left === right ? 'same' : left === undefined ? 'added' : right === undefined ? 'removed' : 'changed'
    return { key, left, right, state }
  })
}

export function manifestDigest(manifest: string, fileName: string): string | undefined {
  const matches = manifest.split(/\r?\n/).flatMap(line => {
    const match = /^([0-9a-fA-F]{64}) [ *](?:\.\/)?(.+)$/.exec(line)
    return match?.[2] === fileName ? [match[1]!.toLowerCase()] : []
  })
  return matches.length === 1 ? matches[0] : undefined
}

export async function sha256(file: Blob): Promise<string> {
  const hash = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(hash), n => n.toString(16).padStart(2, '0')).join('')
}
