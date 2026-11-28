<script setup lang="ts">
import {computed} from 'vue'
import {ArrowRight,ArrowUpRight,Box,Download,GitBranch,Plus} from '@lucide/vue'
import {assetUrl,center,date,loading,t} from '../state'
import RunList from '../RunList.vue'
const stable=computed(()=>center.versions.find(v=>v.latest_stable) || center.versions.find(v=>v.channel==='stable'&&!v.eol) || center.versions.find(v=>v.channel==='stable'))
const stats=computed(()=>center.statistics[0])
const pass=computed(()=>{const s=stats.value;return s && s.success+s.failed ? (100*s.success/(s.success+s.failed)).toFixed(1)+'%' : '—'})
const channels=computed(()=>['stable','longterm','mainline'].map(channel=>center.versions.find(v=>v.channel===channel && !v.eol)).filter(v=>!!v))
</script>
<template>
  <div class="heading"><div><h1>{{t('内核工作台','Kernel workspace')}}</h1><p>{{t('AMD64 与 ARM64 的原生构建、验证与分发。','Native builds, verification and distribution for AMD64 and ARM64.')}}</p></div>
    <div class="actions"><RouterLink class="button" to="/downloads"><Download :size="16"/>{{t('下载内核','Downloads')}}</RouterLink><RouterLink class="button primary" to="/build"><Plus :size="17"/>{{t('申请构建','New build')}}</RouterLink></div></div>
  <section class="hero"><div class="hero-body"><span class="hero-label"><i/>{{t('上游最新稳定版','Latest upstream stable')}}</span><h2>Linux {{stable?.version || '—'}}</h2>
    <div class="hero-sub"><a href="https://www.kernel.org/">kernel.org <ArrowUpRight :size="12"/></a><span v-if="stable">{{date(stable.date)}}</span></div></div></section>
  <div class="metrics"><div><span>{{t('近期构建','Recent builds')}}</span><b>{{stats?.runs ?? '—'}}</b></div><div><span>{{t('运行中','In progress')}}</span><b>{{stats?.in_progress ?? '—'}}</b></div><div :title="t('成功 ÷（成功 + 失败），按快照统计','Passed / (passed + failed) in snapshot')"><span>{{t('构建成功率','Build success rate')}}</span><b>{{pass}}</b></div><div><span>{{t('资产下载次数','Asset downloads')}}</span><b>{{stats?.downloads?.toLocaleString() ?? '—'}}</b></div></div>
  <div class="dash-grid"><section class="panel"><div class="panel-head"><h2>{{t('构建活动','Build activity')}}</h2><RouterLink to="/actions">{{t('全部记录','All runs')}} <ArrowRight :size="14"/></RouterLink></div><RunList :runs="center.builds.slice(0,6)"/></section>
  <div class="side-stack"><section class="panel"><div class="panel-head"><h2>{{t('上游通道','Upstream channels')}}</h2><GitBranch :size="16"/></div><div v-for="v in channels" :key="v.channel" class="channel"><span><i class="signal" :data-channel="v.channel"/>{{v.channel}}</span><a :href="assetUrl(v.url || v.source_url)">{{v.version}} ↗</a></div><p v-if="!channels.length" class="empty">{{loading?t('读取中…','Loading…'):t('暂无上游数据','No upstream data')}}</p></section>
  <section class="panel delivery"><Box :size="23"/><h2>{{t('正式发行','Signed releases')}}</h2><strong>{{center.releases.find(r=>r.latest)?.tag || center.releases[0]?.tag || t('等待首次发布','Awaiting first release')}}</strong><p>{{t('两个架构通过启动与安装验证后，开放签名软件包和 APT 源。','Signed packages and APT are published after boot and installation checks on both architectures.')}}</p><RouterLink class="inline" to="/releases">{{t('查看版本','View releases')}} <ArrowRight :size="14"/></RouterLink></section></div></div>
</template>
