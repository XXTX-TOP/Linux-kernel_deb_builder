<script setup lang="ts">
import {computed, ref} from 'vue'
import {t, type ResourceSeries} from '../state'

const props = defineProps<{series:ResourceSeries}>()
const group = ref(0)
const groups = computed(() => [
  {label:'CPU', unit:'%', names:[t('CPU 忙碌','CPU busy')], keys:['cpu_pct']},
  {label:t('内存与磁盘空间','Memory and disk space'), unit:'GiB', names:[t('已用内存','Memory used'),t('可用磁盘','Disk free')], keys:['memory_gib','free_disk_gib']},
  {label:t('磁盘吞吐','Disk throughput'), unit:'MiB/s', names:[t('读取','Read'),t('写入','Write')], keys:['disk_read_mib_s','disk_write_mib_s']},
  {label:t('网络吞吐','Network throughput'), unit:'MiB/s', names:[t('接收','Receive'),t('发送','Send')], keys:['net_rx_mib_s','net_tx_mib_s']},
  {label:t('资源压力','Linux PSI'), unit:'%', names:['CPU',t('内存','Memory'),'I/O'], keys:['cpu_psi_pct','memory_psi_pct','io_psi_pct']}
])
const colors = ['#1473ac','#be581b','#29805c']
const metric = computed(() => groups.value[group.value]!)
const lines = computed(() => metric.value.keys.map(key => {
  const index = props.series.fields.indexOf(key)
  return props.series.samples.flatMap(row => {
    const time = row[0], value = row[index]
    return typeof time === 'number' && typeof value === 'number' ? [{time, value}] : []
  })
}))
const last = computed(() => Math.max(...props.series.samples.map(row => row[0] ?? 0), 0.001))
const peaks = computed(() => lines.value.map((line, i) => props.series.peak?.[metric.value.keys[i]!] ?? (line.length ? Math.max(...line.map(point => point.value)) : null)))
const peak = computed(() => Math.max(...peaks.value.map(value => value ?? 0), 0))
const polylines = computed(() => lines.value.map(line => line.map(p =>
  (45+p.time/last.value*520).toFixed(1)+','+(138-p.value/Math.max(peak.value,0.001)*110).toFixed(1)
).join(' ')))
</script>
<template>
  <figure class="resources">
    <figcaption><strong>{{t('Runner 资源曲线','Runner resource history')}}</strong>
      <label>{{t('指标','Metric')}} <select v-model.number="group"><option v-for="(g,i) in groups" :value="i" :key="g.label">{{g.label}}</option></select></label>
    </figcaption>
    <svg viewBox="0 0 600 165" role="img" :aria-label="metric.label">
      <title>{{metric.label}} · {{metric.unit}}</title>
      <path d="M45 24v114h520" stroke="currentColor" opacity=".4" fill="none"/>
      <text x="4" y="31">{{peak.toFixed(1)}}</text><text x="5" y="139">0</text>
      <text x="44" y="157">0 s</text><text x="564" y="157" text-anchor="end">{{last.toFixed(1)}} s</text>
      <polyline v-for="(points,i) in polylines" :key="i" :points="points" :stroke="colors[i]" stroke-width="2" fill="none"/>
      <template v-for="(line, i) in lines" :key="'point-'+i"><circle v-if="line.length===1" :cx="45+line[0]!.time/last*520" :cy="138-line[0]!.value/Math.max(peak,0.001)*110" r="2.5" :fill="colors[i]"/></template>
    </svg>
    <ul><li v-for="(name,i) in metric.names" :key="name"><span :style="{backgroundColor:colors[i]}"></span>{{name}} ({{metric.unit}}) · {{peaks[i]?.toFixed(2) ?? '—'}} {{t('峰值','peak')}}</li></ul>
  </figure>
</template>
<style scoped>
.resources{max-width:48rem;margin:1rem 0}.resources figcaption,.resources ul{display:flex;align-items:center;gap:1rem;flex-wrap:wrap}.resources svg{width:100%;height:auto;color:var(--text);margin-top:.4rem}.resources text{fill:currentColor;font:10px sans-serif}.resources ul{margin:0;padding:0;list-style:none}.resources li{display:flex;align-items:center;gap:.3rem}.resources li span{width:.8rem;height:.18rem}
</style>
