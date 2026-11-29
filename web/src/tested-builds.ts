import type {Run} from './state'

/** Only advertise artifacts with a successful matching native qualification job. */
export function testedBuilds(runs:Run[]) {
  return runs.flatMap(run=>run.artifacts.flatMap(asset=>{
    const match=/^(linux|recovered)-(\d+\.\d+(?:\.\d+)?(?:-rc\d+)?)-(amd64|arm64)(?:-(minimal|balanced|generic))?$/.exec(asset.name)
    if(!match || asset.expired || asset.size<=0) return []
    const [,source,version,arch,variant]=match
    const stage=source==='recovered'?'recover':'Validate '+version+' · '+arch
    const proof=run.jobs.find(job=>job.conclusion==='success' && job.name.split(' / ').pop()===stage)
    if(!proof) return []
    return [{source,version,arch,profile:variant||'generic',asset,run,job:proof}]
  }))
}
