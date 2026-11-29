<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import ResourceChart from '../components/ResourceChart.vue'
import {ArrowUpRight,ChevronLeft,ChevronRight} from '@lucide/vue'
import {assetUrl,center,repoUrl,t} from '../state'
const suite=ref(''), state=ref(''), arch=ref(''), page=ref(0)
const outcomes=['PASS','FAIL','ERROR','SKIP']
const suites=computed(()=>[...new Set(center.lab.map(row=>row.suite))].sort())
const selected=computed(()=>center.lab.filter(r=>(!suite.value||r.suite===suite.value)&&(!state.value||r.status===state.value)&&(!arch.value||r.arch===arch.value)))
const counts=computed(()=>Object.fromEntries(outcomes.map(s=>[s,center.lab.filter(r=>r.status===s).length])))
const rate=computed(()=>{const total=counts.value.PASS+counts.value.FAIL+counts.value.ERROR;return total?(100*counts.value.PASS/total).toFixed(1)+'%':'—'})
const pages=computed(()=>Math.max(1,Math.ceil(selected.value.length/25)))
watch([suite,state,arch],()=>{page.value=0})
watch(pages,n=>{page.value=Math.min(n-1,page.value)})
</script>
<template>
  <div class="heading"><div><h1>{{t('内核构建与验证实验室','Kernel Build & Validation Lab')}}</h1><p>{{t('按架构、测试项目和结果查看实际测量与原始记录。','Inspect measurements and original records by architecture, suite and outcome.')}}</p></div>
    <a class="button" :href="repoUrl+'/actions'">GitHub Actions <ArrowUpRight :size="15"/></a></div>
  <div class="metrics">
    <div><span>{{t('测试记录','Recorded tests')}}</span><b>{{center.lab.length}}</b></div>
    <div :title="t('通过数除以通过、失败与执行错误总数','Passed divided by passed, failed and errored')"><span>{{t('已执行通过率','Execution pass rate')}}</span><b>{{rate}}</b></div>
    <div><span>{{t('跳过','Skipped')}}</span><b>{{counts.SKIP}}</b></div>
    <div><span>{{t('报告标记的性能回归','Reported regressions')}}</span><b>{{center.lab.some(r=>r.suite==='qemu-benchmark')?center.lab.filter(r=>r.regression).length:'—'}}</b></div>
  </div>
  <section class="panel"><div class="panel-head"><h2>{{t('实验记录','Experiment records')}}</h2><a href="./api/v1/lab.json">JSON ↗</a></div>
    <div class="filters"><label>{{t('测试项目','Suite')}} <select v-model="suite"><option value="">{{t('全部','All')}}</option><option v-for="s in suites" :key="s">{{s}}</option></select></label>
      <label>{{t('架构','Arch')}} <select v-model="arch"><option value="">{{t('全部','All')}}</option><option>amd64</option><option>arm64</option></select></label>
      <label>{{t('结果','Outcome')}} <select v-model="state"><option value="">{{t('全部','All')}}</option><option v-for="s in outcomes" :key="s">{{s}}</option></select></label></div>
    <p v-if="!selected.length" class="empty">{{t('当前筛选没有已记录的实验。','No recorded experiments match these filters.')}}</p>
    <article v-for="(r,i) in selected.slice(page*25,(page+1)*25)" :key="page*25+i" class="lab-entry">
      <div><span class="lab-status" :data-outcome="r.status">{{r.status}}</span> <strong>{{r.name}}</strong></div>
      <p>{{[r.suite,r.arch,r.baseline ? r.baseline+' → '+r.version:r.version,r.profile,r.compiler,r.seconds!=null?r.seconds+' s':''].filter(Boolean).join(' · ')}}</p>
      <details><summary>{{t('环境与证据','Environment and evidence')}}</summary><p v-if="r.environment">{{r.environment}}</p><p v-if="r.detail">{{r.detail}}</p><ResourceChart v-if="r.resource_series" :series="r.resource_series"/><p v-if="r.sha">{{r.sha}}</p>
        <a :href="assetUrl(r.url)">{{t('来源记录','Source record')}} ↗</a> <a v-if="r.artifact_url" :href="assetUrl(r.artifact_url)">{{t('报告与日志','Report and logs')}} ↗</a></details>
    </article>
    <div v-if="pages>1" class="lab-pages"><button :disabled="page===0" :aria-label="t('上一页','Previous page')" @click="page--"><ChevronLeft :size="16"/></button><span>{{page+1}} / {{pages}}</span><button :disabled="page+1>=pages" :aria-label="t('下一页','Next page')" @click="page++"><ChevronRight :size="16"/></button></div>
  </section>
</template>
<style scoped>
.filters,.lab-pages{display:flex;align-items:center;gap:1rem;flex-wrap:wrap;padding:1rem}.filters label{display:flex;align-items:center;gap:.4rem}.lab-entry{border-top:1px solid var(--line);padding:.85rem 1rem;overflow-wrap:anywhere}.lab-entry p{font-size:.85rem;margin:.4rem 0}.lab-entry details{font-size:.85rem}.lab-entry summary{cursor:pointer}.lab-status{font-family:monospace;font-weight:bold;color:#16734b}.lab-status[data-outcome=FAIL],.lab-status[data-outcome=ERROR]{color:#c84027}.lab-status[data-outcome=SKIP]{color:#85662d}.lab-pages{justify-content:center}
</style>
