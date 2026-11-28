<script setup lang="ts">
import {ArrowUpRight,Clock3,ExternalLink,GitCommitHorizontal} from '@lucide/vue'
import {reactive} from 'vue'
import {latestJobs} from './live'
import {assetUrl,date,status,t,type Job,type Run} from './state'
defineProps<{runs:Run[];expanded?:boolean}>()
const live=reactive<Record<number,Job[]>>({}), pending=reactive<Record<number,boolean>>({}), failed=reactive<Record<number,boolean>>({})
async function check(id:number){
  pending[id]=true
  try{live[id]=await latestJobs(id);failed[id]=false}catch{failed[id]=true}finally{pending[id]=false}
}
function duration(start:string,end:string|null){if(!end)return '—'; const seconds=Math.max(0,Math.floor((Date.parse(end)-Date.parse(start))/1000)); return Math.floor(seconds/60)+'m '+(seconds%60)+'s'}
function targets(run:Run){return ['amd64','arm64'].filter(a=>run.jobs.some(j=>j.name.toLowerCase().includes(a))).join(' / ') || '—'}
</script>
<template>
  <p v-if="!runs.length" class="empty">{{t('暂无匹配的运行记录','No matching runs')}}</p>
  <details v-for="run in runs" :key="run.id" class="run" :open="expanded && runs.length===1">
    <summary><div class="run-main"><span class="run-number">#{{run.number}}</span><strong>{{run.title || run.workflow}}</strong><small>{{targets(run)}} · <GitCommitHorizontal :size="12"/> {{run.sha.slice(0,7)}}</small></div><div class="run-right"><span class="badge" :data-status="run.conclusion || run.status"><i/>{{status(run.conclusion || run.status)}}</span><small>{{date(run.started_at,true)}}</small></div></summary>
    <div class="run-detail"><a :href="assetUrl(run.url)" class="inline">{{t('GitHub 运行记录','GitHub run')}} <ArrowUpRight :size="13"/></a>
      <button class="live-job" :disabled="pending[run.id]" @click="check(run.id)">{{t('在线查询作业','Fetch live jobs')}}</button><span v-if="failed[run.id]" class="muted">{{t('GitHub API 暂不可用','GitHub API unavailable')}}</span>
      <div v-for="job in live[run.id] || run.jobs" :key="job.id" class="split-line"><a :href="assetUrl(job.url)"><span>{{job.name}}<small v-if="job.failed_step" class="failed-step">{{job.failed_step}}</small><small v-if="job.runner_name" class="runner">{{job.runner_name}}</small></span> <ExternalLink :size="11"/></a><span>{{status(job.conclusion || job.status)}} · {{duration(job.started_at,job.completed_at)}}</span></div>
      <div v-if="run.artifacts.length" class="asset-links"><a v-for="a in run.artifacts.filter(a=>!a.expired)" :key="a.name" :href="assetUrl(a.url)">{{a.name}} ↗</a></div>
    </div>
  </details>
</template>
