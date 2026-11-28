import {repository,type Job,type Run} from './state'

interface RemoteRun {
  id:number;run_number:number;display_title:string;name:string;event:string;status:string;conclusion:string|null;
  run_started_at:string;updated_at:string;head_sha:string;html_url:string
}
interface RemoteJob {
  id:number;name:string;status:string;conclusion:string|null;started_at:string;completed_at:string|null;html_url:string;
  labels:string[];runner_name:string;steps:{name:string;conclusion:string|null}[]
}
async function get<T>(endpoint:string):Promise<T> {
  const response=await fetch('https://api.github.com/repos/'+repository+'/'+endpoint,{headers:{Accept:'application/vnd.github+json'}})
  if(!response.ok) throw new Error('GitHub HTTP '+response.status)
  return response.json()
}
export async function latestRuns(saved:Run[]):Promise<Run[]> {
  const {workflow_runs}=await get<{workflow_runs:RemoteRun[]}>('actions/workflows/build.yml/runs?branch='+encodeURIComponent(import.meta.env.VITE_DEFAULT_BRANCH||'triple')+'&per_page=18')
  return workflow_runs.map(r=>({id:r.id,number:r.run_number,title:r.display_title,workflow:r.name,event:r.event,status:r.status,
    conclusion:r.conclusion,started_at:r.run_started_at,updated_at:r.updated_at,sha:r.head_sha,url:r.html_url,
    jobs:saved.find(s=>s.id===r.id)?.jobs||[],artifacts:saved.find(s=>s.id===r.id)?.artifacts||[]}))
}
export async function latestJobs(id:number):Promise<Job[]> {
  const {jobs}=await get<{jobs:RemoteJob[]}>('actions/runs/'+id+'/jobs?per_page=100')
  return jobs.map(j=>({id:j.id,name:j.name,status:j.status,conclusion:j.conclusion,started_at:j.started_at,
    completed_at:j.completed_at,url:j.html_url,failed_step:j.steps?.find(s=>s.conclusion==='failure')?.name,
    labels:j.labels,runner_name:j.runner_name}))
}
