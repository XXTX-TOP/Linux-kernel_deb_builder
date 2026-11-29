import type {Run} from './state'

/** Only advertise artifacts with a successful matching native qualification job. */
export function testedBuilds(runs:Run[]) {
  return runs.flatMap(run=>run.artifacts.flatMap(asset=>{
    const match=/^(linux|recovered)-(\d+\.\d+(?:\.\d+)?(?:-rc\d+)?)-(amd64|arm64)(?:-(minimal|balanced|generic))?(?:-attempt-([1-9][0-9]*))?$/.exec(asset.name)
    if(!match || asset.expired || asset.size<=0) return []
    const [,source,version,arch,variant,attempt]=match
    if(source==='linux' && (run.native_artifact_index || attempt) && !asset.validated_job) return []
    const stage=source==='recovered'?'recover':'Validate '+version+' · '+arch
    const proof=run.jobs.find(job=>job.conclusion==='success' && (!asset.validated_job || job.id===asset.validated_job) && job.name.split(' / ').pop()===stage)
    if(!proof) return []
    return [{source,version,arch,profile:variant||'generic',asset,run,job:proof}]
  }))
}
