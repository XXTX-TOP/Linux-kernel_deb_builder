<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref,watch} from 'vue'
import {useRoute} from 'vue-router'
import {Activity,ArrowUpRight,BookOpen,Boxes,CheckCheck,ChevronRight,CircleHelp,Download,FlaskConical,GitBranch,Globe,HardDrive,LayoutDashboard,Menu,Monitor,Moon,PanelLeftClose,Plus,RefreshCw,ShieldCheck,SlidersHorizontal,Sun,Terminal} from '@lucide/vue'
import {t,locale,theme,refresh,errors,loading,updated,date,repoUrl} from './state'
const route = useRoute(), drawer=ref(false)
const nav = computed(()=>[
  {title:t('工作空间','Workspace'),items:[['/',t('项目概览','Overview'),LayoutDashboard],['/downloads',t('内核下载','Downloads'),Download],['/build',t('在线构建','New build'),Plus],['/organization','LinuxKernelBuilder',GitBranch],['/platforms',t('发行版与硬件','Platforms'),HardDrive],['/openwrt','OpenWrt Builder',Boxes],['/actions',t('构建监控','Build monitor'),Activity],['/releases',t('版本管理','Releases'),GitBranch]]},
  {title:t('工程工具','Engineering'),items:[['/analytics',t('运行分析','Actions Analytics'),Activity],['/configs',t('配置中心','Configs'),SlidersHorizontal],['/security',t('安全验证','Verification'),ShieldCheck],['/benchmarks',t('性能测试','Benchmarks'),FlaskConical],['/lab',t('验证实验室','Testing lab'),CheckCheck],['/compatibility',t('兼容性','Compatibility'),HardDrive]]},
  {title:t('资源','Resources'),items:[['/installation',t('安装指南','Installation'),Terminal],['/community',t('社区与反馈','Community'),CircleHelp],['/docs',t('开发文档','Documentation'),BookOpen]]}
])
const current = computed(()=>nav.value.flatMap(n=>n.items).find(n=>n[0]===route.path)?.[1]?.toString() || 'Kernel Center')
watch(()=>route.fullPath,()=>{drawer.value=false})
watch([current,locale],()=>{document.title=current.value+' · XXTX Kernel Center';document.documentElement.lang=locale.value==='zh'?'zh-CN':'en';localStorage.setItem('kernel-language',locale.value)},{immediate:true})
watch(theme,mode=>{document.documentElement.dataset.theme=mode;localStorage.setItem('kernel-theme',mode)},{immediate:true})
function nextTheme(){theme.value=theme.value==='auto'?'light':theme.value==='light'?'dark':'auto'}
const themeLabel=computed(()=>theme.value==='auto'?t('跟随系统','System'):theme.value==='dark'?t('深色','Dark'):t('浅色','Light'))
let timer:number
onMounted(()=>{void refresh();timer=window.setInterval(()=>{if(!document.hidden) void refresh()},180000)})
onUnmounted(()=>clearInterval(timer))
</script>
<template>
  <a class="skip" href="#content" @click.prevent="($refs.main as HTMLElement).focus()">{{t('跳至正文','Skip to content')}}</a>
  <button v-if="drawer" class="scrim" :aria-label="t('关闭菜单','Close menu')" @click="drawer=false"></button>
  <aside :class="{open:drawer}">
    <RouterLink to="/" class="brand"><span class="monogram">XX</span><span>XXTX <b>Kernel Center</b></span></RouterLink>
    <button class="mobile close" @click="drawer=false" :aria-label="t('关闭菜单','Close menu')"><PanelLeftClose :size="18"/></button>
    <nav v-for="g in nav" :key="g.title"><p>{{g.title}}</p><RouterLink v-for="[path,label,icon] in g.items" :key="String(path)" :to="String(path)" active-class="active"><component :is="icon" :size="17"/>{{label}}</RouterLink></nav>
    <a class="repofoot" :href="repoUrl"><Boxes :size="16"/> XXTX-TOP <ArrowUpRight :size="14"/></a>
  </aside>
  <div class="workspace">
    <header class="topbar"><button class="mobile" @click="drawer=!drawer" :aria-expanded="drawer" :aria-label="t('导航','Navigation')"><Menu :size="20"/></button>
      <div class="crumb">{{t('工作空间','Workspace')}} <ChevronRight :size="13"/> <strong>{{current}}</strong></div>
      <div class="tools"><button @click="locale=locale==='zh'?'en':'zh'"><Globe :size="15"/>{{locale==='zh'?'EN':'中文'}}</button>
        <button @click="nextTheme" :aria-label="t('主题','Theme')+' · '+themeLabel"><component :is="theme==='dark'?Moon:theme==='light'?Sun:Monitor" :size="15"/><span>{{themeLabel}}</span></button>
        <a :href="repoUrl">GitHub <ArrowUpRight :size="14"/></a></div>
    </header>
    <main id="content" ref="main" tabindex="-1">
      <div v-if="errors.length" class="notice" role="status">{{t('部分快照暂时无法读取','Some snapshots are unavailable')}} · {{errors.join(', ')}} <button @click="refresh">{{t('重试','Retry')}}</button></div>
      <RouterView/>
      <footer><span><CheckCheck :size="14"/> {{t('数据快照','Data snapshot')}} · {{updated ? date(updated,true) : '—'}}</span><button @click="refresh" :disabled="loading"><RefreshCw :size="13"/> {{t('刷新','Refresh')}}</button></footer>
    </main>
  </div>
</template>
