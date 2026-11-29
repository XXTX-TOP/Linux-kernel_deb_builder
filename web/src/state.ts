import {reactive, ref} from 'vue'

export const repository: string = import.meta.env.VITE_REPOSITORY || 'XXTX-TOP/Linux-kernel_deb_builder'
export const repoUrl = 'https://github.com/' + repository
export const locale = ref(localStorage.getItem('kernel-language') === 'en' ? 'en' : 'zh')
export const theme = ref(localStorage.getItem('kernel-theme') || 'auto')
export const t = (zh: string, en: string) => locale.value === 'zh' ? zh : en
export function assetUrl(url?: string | null): string | undefined {
  if (!url) return
  try { const value = new URL(url); if (value.protocol === 'https:') return value.href } catch { /* missing or relative upstream link */ }
}
export interface Version {version:string;channel:string;date:string;eol:boolean;latest_stable?:boolean;url:string;source_url:string}
export interface Asset {name:string;url:string;size:number;downloads:number;arch:string}
export interface Release {tag:string;version:string;revision:string|number;published_at:string;url:string;assets:Asset[];latest?:boolean;signature_verified?:boolean}
export interface Job {failed_step?:string|null;labels?:string[];runner_name?:string;id:number;name:string;url:string;status:string;conclusion:string|null;started_at:string;completed_at:string|null}
export interface Run {native_artifact_index?:boolean;id:number;number:number;title:string;workflow:string;event:string;status:string;conclusion:string|null;started_at:string;updated_at:string;sha:string;url:string;jobs:Job[];artifacts:{name:string;url:string;size:number;expired:boolean;validated_job?:number;validated_attempt?:number}[]}
export interface Stats {compile_records?:{version:string;arch:string;profile:string;compile_seconds:number;parallel_jobs:number;ccache_hit_percent:number|null;package_bytes:number|null;url:string}[];architectures?:{arch:string;jobs:number;success:number;failed:number;in_progress:number;median_seconds:number|null;total_seconds:number}[];download_history?:{date:string;downloads:number}[];runs:number;success:number;failed:number;in_progress:number;releases:number;downloads:number}
export interface Config {id:string;name:string;arch:string;profile:string;version:string;source_kind:string;url:string;values:Record<string,string>;scope?:string}
export interface Compatibility {version:string;arch:string;profile:string;distribution:string;status:string;source_kind:string;url:string}
export interface Benchmark {arch:string;run_id:number;url:string;metrics:{name:string;baseline_ms:number;candidate_ms:number;change_pct:number}[];baseline:string;candidate:string}
export interface Security {id:string;title:string;status:string;url:string;date:string;description:string}
export interface ResourceSeries {fields:string[];samples:(number|null)[][];peak?:Record<string,number|null>}
export interface LabRecord {resource_series?:ResourceSeries;suite:string;name:string;arch:string;profile:string;version:string;status:'PASS'|'FAIL'|'ERROR'|'SKIP';url:string;artifact_url?:string;run_id?:number;sha?:string;environment?:string;baseline?:string;compiler?:string;seconds?:number|null;repeat?:string;regression?:boolean;detail?:string}
export interface ActionsAnalytics {
  runs:number;completed:number;success:number;runner_seconds:number;generated_at:string;window_start:string;source:string
  average_first_runner_wait_seconds:number|null;average_execution_seconds:number|null;wait_samples:number;duration_samples:number
  automatic_recovery?:{recovered:number;failed:number;unresolved:number}
  retry_success:number;retry_samples:number;requests:number;duplicate_requests:number;live_artifacts:number;artifact_bytes:number;expiring_7days:number
  workflows:{path:string;family:string;runs:number;failed:number;runner_seconds:number}[]
  queue:{key:string;event:string;status:string;conclusion:string|null;priority:number;url:string|null}[]
}
interface Catalog {'actions-analytics':ActionsAnalytics[];lab:LabRecord[];versions:Version[];releases:Release[];builds:Run[];statistics:Stats[];configs:Config[];compatibility:Compatibility[];benchmarks:Benchmark[];security:Security[]}
export const center = reactive<Catalog>({'actions-analytics':[],lab:[],versions:[],releases:[],builds:[],statistics:[],configs:[],compatibility:[],benchmarks:[],security:[]})
export const loading = ref(true)
export const errors = ref<string[]>([])
export const updated = ref('')
export async function refresh() {
  if (active) return
  active = true
  loading.value = true
  const failures: string[] = []
  async function load<K extends keyof Catalog>(key: K) {
    try {
      const res = await fetch('./api/v1/' + key + '.json', {cache:'no-cache'})
      if (!res.ok) throw new Error(String(res.status))
      const snapshot = await res.json()
      if (!Array.isArray(snapshot.items)) throw new Error('Invalid snapshot')
      Object.assign(center, {[key]:snapshot.items})
      if (key === 'builds') updated.value = snapshot.generated_at
    } catch { failures.push(key) }
  }
  try { await Promise.all((Object.keys(center) as (keyof Catalog)[]).map(load)); errors.value = failures }
  finally { loading.value = false; active = false }
}
let active = false
export const formatBytes = (n:number) => n >= 1048576 ? (n / 1048576).toFixed(1)+' MiB' : Math.ceil(n / 1024)+' KiB'
export function date(value?:string|null, compact=false) {
  if (!value || !Number.isFinite(Date.parse(value))) return '—'
  return new Intl.DateTimeFormat(locale.value === 'en' ? 'en-GB' : 'zh-CN',
    compact ? {month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}
      : {year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value))
}
export function status(value?:string|null) {
  const names: Record<string,[string,string]> = {success:['通过','Passed'],failure:['失败','Failed'],in_progress:['运行中','Running'],queued:['排队中','Queued'],cancelled:['已取消','Cancelled'],skipped:['已跳过','Skipped'],completed:['已结束','Completed'],timed_out:['超时','Timed out'],waiting:['等待中','Waiting']}
  return value && names[value] ? t(...names[value]) : value || '—'
}
