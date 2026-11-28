/** Compare upstream release components in a local uname -r string. */
export function upstreamParts(value:string): number[] | undefined {
  const match=/^(\d+)\.(\d+)(?:\.(\d+))?(?:-rc(\d+))?(?:[-+][a-zA-Z0-9._+~-]+)?$/.exec(value.trim())
  if (!match) return
  const result=[Number(match[1]),Number(match[2]),Number(match[3]||'0'),match[4]?0:1,Number(match[4]||'0')]
  if (result.every(Number.isSafeInteger)) return result
}
export function compareUpstream(local:string, target:string) {
  const a=upstreamParts(local), b=upstreamParts(target)
  if (!a||!b) return undefined
  for(let i=0;i<a.length;i++) if(a[i]!==b[i]) return Math.sign(a[i]-b[i])
  return 0
}
