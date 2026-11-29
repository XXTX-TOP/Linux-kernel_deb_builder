<script setup lang="ts">
import {computed, ref} from 'vue'
import {assetUrl, center, date, formatBytes, loading, repoUrl, t} from '../state'

const snapshot = computed(() => center['actions-analytics'][0])
const family = ref('')
const families = computed(() => [...new Set(snapshot.value?.workflows.map(w => w.family) ?? [])].sort())
const workflows = computed(() => snapshot.value?.workflows.filter(w => !family.value || w.family === family.value) ?? [])
const percent = (n:number, total:number) => total ? (n * 100 / total).toFixed(1) + '%' : '—'
const minutes = (n:number|null) => n === null ? '—' : (n / 60).toFixed(1)
const counters = computed(() => {
  const s = snapshot.value
  if (!s) return []
  return [
    [t('已结束运行成功率','Completed run success'), percent(s.success,s.completed), s.success + ' / ' + s.completed],
    [t('首次运行平均候机','Mean wait for first runner'), minutes(s.average_first_runner_wait_seconds) + ' min', s.wait_samples + t(' 个样本',' samples')],
    [t('平均执行跨度','Mean execution span'), minutes(s.average_execution_seconds) + ' min', s.duration_samples + t(' 个样本',' samples')],
    [t('运行器执行用量','Runner time'), minutes(s.runner_seconds) + ' min', t('已结束的作业','Completed jobs')],
    ...(s.automatic_recovery ? [[t('自动恢复成功率','Automatic recovery'),
      percent(s.automatic_recovery.recovered,s.automatic_recovery.recovered+s.automatic_recovery.failed),
      t('成功 / 失败 / 待确认','Recovered / failed / unresolved')+' · '+[s.automatic_recovery.recovered,s.automatic_recovery.failed,s.automatic_recovery.unresolved].join(' / ')]] : []),
    [t('失败后复跑成功率','Successful retries'), percent(s.retry_success,s.retry_samples), s.retry_success + ' / ' + s.retry_samples],
    [t('已合并重复请求','Coalesced requests'), percent(s.duplicate_requests,s.requests+s.duplicate_requests), s.duplicate_requests + ' / ' + (s.requests+s.duplicate_requests)],
    [t('有效工件总量','Live artifact storage'), formatBytes(s.artifact_bytes), s.live_artifacts + t(' 个工件',' artifacts')],
    [t('七天内到期','Expiring in seven days'), String(s.expiring_7days), t('全仓库有效工件','Repository inventory')]
  ]
})
const samples = computed(() => (center.statistics[0]?.compile_records ?? []).filter(r => r.ccache_hit_percent != null))
const hitRate = computed(() => samples.value.length ? (samples.value.reduce((s,r) => s+(r.ccache_hit_percent ?? 0),0)/samples.value.length).toFixed(1)+'%' : '—')
const tests = computed(() => center.lab.filter(r => ['PASS','FAIL','ERROR','SKIP'].includes(r.status)))
</script>
<template>
  <div class="heading"><div><h1>{{t('Actions 运行分析','Actions Analytics')}}</h1><p v-if="snapshot">{{date(snapshot.window_start,true)}} — {{date(snapshot.generated_at,true)}} · {{snapshot.runs}} {{t('次默认分支运行','default-branch runs')}}</p></div><a class="button" :href="repoUrl+'/actions/workflows/orchestrator.yml'">{{t('打开任务调度','Open scheduler')}} ↗</a></div>
  <p v-if="!snapshot" class="empty">{{loading?t('正在读取运行记录…','Loading measurements…'):t('尚无通过校验的运行分析报告','No verified analytics report available')}}</p>
  <template v-else>
    <div class="metrics analytics-counters"><div v-for="c in counters" :key="c[0]"><span>{{c[0]}}</span><b>{{c[1]}}</b><small>{{c[2]}}</small></div></div>
    <section class="panel"><div class="panel-head"><h2>{{t('工作流用量','Workflow usage')}}</h2><label>{{t('任务类型','Family')}} <select v-model="family"><option value="">{{t('全部','All')}}</option><option v-for="f in families" :key="f">{{f}}</option></select></label></div>
      <div class="scroll-table"><table><thead><tr><th>{{t('工作流','Workflow')}}</th><th>{{t('运行次数','Runs')}}</th><th>{{t('失败','Failed')}}</th><th>{{t('运行器分钟','Runner minutes')}}</th></tr></thead><tbody><tr v-for="w in workflows" :key="w.path"><td><a :href="repoUrl+'/actions/workflows/'+w.path.split('/').at(-1)">{{w.path.split('/').at(-1)}}</a></td><td>{{w.runs}}</td><td>{{w.failed}}</td><td>{{minutes(w.runner_seconds)}}</td></tr></tbody></table></div></section>
    <section class="panel"><div class="panel-head"><h2>{{t('XAO 请求','XAO requests')}}</h2><a :href="repoUrl+'/blob/xao-state/queue.json'">{{t('完整队列','Queue history')}} ↗</a></div>
      <p v-if="!snapshot.queue.length" class="empty">{{t('取样时没有请求','No requests at snapshot time')}}</p>
      <div v-for="q in snapshot.queue" :key="q.key" class="request"><span>P{{q.priority}}</span><b>{{q.event}}</b><span>{{q.conclusion || q.status}}</span><a v-if="q.url" :href="assetUrl(q.url)">{{t('运行记录','Run')}} ↗</a></div></section>
    <section class="panel"><div class="panel-head"><h2>{{t('构建与测试样本','Build and test samples')}}</h2><RouterLink to="/lab">{{t('查看验证项目','Validation records')}} ↗</RouterLink></div><div class="request"><b>Ccache</b><span>{{hitRate}} · {{samples.length}} {{t('份构建记录的平均命中率','build records, mean hit rate')}}</span></div><div class="request"><b>{{t('已执行测试占比','Executed tests')}}</b><span>{{percent(tests.filter(r=>r.status!=='SKIP').length,tests.length)}} · {{tests.length}} {{t('条已上报测试','reported tests')}}</span></div></section>
    <p><a :href="assetUrl(snapshot.source)">{{t('查看统计工作流与原始报告','Measurement run and raw report')}} ↗</a></p>
  </template>
</template>
<style scoped>
.analytics-counters small{display:block;margin-top:.25rem;color:var(--muted)}.panel{margin-top:1rem}.scroll-table{overflow:auto}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.6rem .9rem;border-top:1px solid var(--line);white-space:nowrap}.request{display:flex;align-items:center;gap:1rem;flex-wrap:wrap;padding:.8rem 1rem;border-top:1px solid var(--line)}label{font-size:.85rem}.analytics-counters b{white-space:nowrap}
</style>
