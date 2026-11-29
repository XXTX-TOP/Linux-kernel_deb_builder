<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {repoUrl,t,assetUrl} from '../state'
type Device={id:string;label:string;stock_bytes:number|null}
type Target={url:string;kernel:{version:string;vermagic:string};devices:Device[]}
type Catalog={versions:Record<string,Record<string,Target>>;editions:Record<string,string[]>;features:Record<string,string[]>}
const catalog=ref<Catalog|null>(null), error=ref(false), copied=ref(false)
const version=ref('25.12.6'), target=ref('x86/64'), device=ref('generic'), edition=ref('standard')
const mode=ref('imagebuilder'), features=ref<string[]>([]), search=ref('')
const entry=computed(()=>catalog.value?.versions[version.value]?.[target.value])
const devices=computed(()=>entry.value?.devices.filter(d=>(d.label+' '+d.id).toLowerCase().includes(search.value.trim().toLowerCase())) || [])
const selected=computed(()=>devices.value.find(d=>d.id===device.value))
const active=computed(()=>new Set([...(catalog.value?.editions[edition.value] || []), ...features.value]))
const conflict=computed(()=>active.value.has('offload') && active.value.has('sqm') ? t('SQM 与流量卸载需要分开测试。','Choose SQM or flow offload.') :
  active.value.has('virtio') && !['x86/64','armsr/armv8'].includes(target.value) ? t('虚拟化配置适用于 x86 和 ARM64 虚拟设备。','Virtual configurations require an x86 or ARM64 virtual target.') : '')
const packages=computed(()=>[...new Set(['luci','luci-i18n-base-zh-cn', ...[...active.value].flatMap(f=>catalog.value?.features[f]||[])])].sort())
const isFirmware=computed(()=>['imagebuilder','full'].includes(mode.value))
const effectiveEdition=computed(()=>isFirmware.value?edition.value:'standard')
const effectiveFeatures=computed(()=>isFirmware.value?features.value:[])
const issue=computed(()=>repoUrl+'/issues/new?'+new URLSearchParams({template:'openwrt.yml',version:version.value,target:target.value,device:device.value,edition:effectiveEdition.value,mode:mode.value,features:effectiveFeatures.value.join(',')}).toString())
type Firmware={tag:string;version:string;target:string;device:string;edition:string;evidence:string}
type Feed={tag:string;version:string;target:string;format:'apk'|'ipk'}
const releases=ref<Firmware[]>([])
const feeds=ref<Feed[]>([])
const releaseError=ref(false),feedError=ref(false)
const selectedReleases=computed(()=>releases.value.filter(row=>row.version===version.value && row.target===target.value && row.device===device.value))
const selectedFeeds=computed(()=>feeds.value.filter(row=>row.version===version.value && row.target===target.value))
async function loadIndex<T>(name:string):Promise<T[]>{
  const response=await fetch(import.meta.env.BASE_URL+'api/v1/'+name+'.json')
  if(!response.ok)throw Error('Index unavailable')
  const data=await response.json()
  if(!Array.isArray(data.items))throw Error('Invalid index')
  return data.items
}
async function loadReleases(){
  releaseError.value=false
  try{releases.value=await loadIndex<Firmware>('openwrt-releases')}catch{releaseError.value=true}
}
async function loadFeeds(){
  feedError.value=false
  try{feeds.value=await loadIndex<Feed>('openwrt-feeds')}catch{feedError.value=true}
}
function feedIndex(feed:Feed){
  return import.meta.env.BASE_URL+'openwrt/feeds/'+encodeURIComponent(feed.tag)+'/'+(feed.format==='apk'?'packages.adb':'Packages.gz')
}
const command=computed(()=>selected.value && (!isFirmware.value || !conflict.value) ? 'gh workflow run openwrt-build.yml -R '+repoUrl.replace('https://github.com/','')+' --ref triple'+
  [['version',version.value],['target',target.value],['device',device.value],['edition',effectiveEdition.value],['mode',mode.value],...(effectiveFeatures.value.length?[['features',effectiveFeatures.value.join(',')]]:[])].map(([k,v])=>' -f '+k+'='+v).join('') : '')
watch(devices, rows=>{if(!rows.some(row=>row.id===device.value)) device.value=rows[0]?.id||''})
watch(command,()=>{copied.value=false})
async function load(){try{error.value=false;const r=await fetch(import.meta.env.BASE_URL+'openwrt-catalog.json');if(!r.ok)throw Error();catalog.value=await r.json()}catch{error.value=true}}
async function copy(){try{await navigator.clipboard.writeText(command.value); copied.value=true}catch{document.querySelector('textarea')?.select()}}
onMounted(()=>{void load();void loadReleases();void loadFeeds()})
</script>
<template>
<div class="heading"><div><h1>OpenWrt Builder</h1><p>{{t('为指定设备生成固件或 SDK 软件包，查看该设备的上游内核和实际构建记录。','Build firmware or an SDK package for a specific device and inspect its upstream kernel and build records.')}}</p></div>
<a class="button" :href="repoUrl+'/actions/workflows/openwrt-build.yml'">GitHub Actions ↗</a></div>
<p v-if="error" role="alert">{{t('设备目录加载失败。','Device catalog unavailable.')}} <button @click="load">{{t('重试','Retry')}}</button></p>
<p v-else-if="!catalog" role="status">{{t('正在读取设备目录…','Loading device catalog…')}}</p>
<template v-else>
<section class="panel firmware"><h2>{{t('选择设备','Select device')}}</h2><div class="choices">
<label>OpenWrt<select v-model="version"><option v-for="v in Object.keys(catalog.versions)" :key="v">{{v}}</option></select></label>
<label>Target / Subtarget<select v-model="target"><option v-for="v in Object.keys(catalog.versions[version])" :key="v">{{v}}</option></select></label>
<label>{{t('搜索型号','Search models')}}<input v-model="search" type="search" :placeholder="t('输入型号或配置名','Model or profile ID')"></label>
<label>{{t('设备配置','Device profile')}}<select v-model="device"><option v-for="d in devices" :key="d.id" :value="d.id">{{d.label}} · {{d.id}}</option></select></label>
</div><p v-if="!devices.length">{{t('该平台下没有符合条件的型号。','No matching devices for this target.')}}</p>
<p v-if="entry">Linux {{entry.kernel.version}} · <a :href="entry.url+'/profiles.json'">{{t('官方设备清单','Upstream profiles')}}</a><span v-if="selected?.stock_bytes"> · {{t('上游镜像','Stock image')}} {{(selected.stock_bytes/1048576).toFixed(1)}} MiB</span></p></section>
<section class="panel firmware"><h2>{{t('构建配置','Build configuration')}}</h2><div class="choices">
<label>{{t('构建方式','Build mode')}}<select v-model="mode"><option value="imagebuilder">ImageBuilder</option><option value="full">Full source</option><option value="sdk">SDK · xxtx-platform</option><option value="catalog">{{t('核验设备目录','Verify catalog')}}</option></select></label>
<label v-if="['full','imagebuilder'].includes(mode)">{{t('固件类型','Firmware edition')}}<select v-model="edition"><option v-for="(_,e) in catalog.editions" :key="e">{{e}}</option></select></label></div>
<template v-if="['full','imagebuilder'].includes(mode)"><fieldset><legend>{{t('可选功能','Optional features')}}</legend><label v-for="(pkgs,f) in catalog.features" :key="f" :title="pkgs.join(', ')"><input type="checkbox" :value="f" v-model="features" :disabled="catalog.editions[edition].includes(f)" :checked="active.has(f)"> {{f}}</label></fieldset>
<p>{{t('请求的软件包','Requested packages')}} · {{packages.join(', ')}}</p><p>{{t('依赖和最终体积由所选版本的官方构建工具核算。','The official build tool resolves dependencies and records final image sizes.')}}</p></template>
<p v-if="isFirmware && conflict" role="alert">{{conflict}}</p>
<label v-if="command">{{t('在有此仓库 Actions 权限的终端运行','Run in a terminal with Actions access')}}<textarea readonly rows="3" :value="command"></textarea></label>
<button :disabled="!command" @click="copy">{{copied?t('已复制','Copied'):t('复制构建命令','Copy build command')}}</button> <a v-if="command" class="button" :href="issue">{{t('提交 GitHub 构建申请','Submit GitHub build request')}}</a></section>
<section class="panel firmware"><h2>{{t('已签名固件','Signed firmware')}}</h2>
<p v-if="releaseError" role="alert">{{t('固件索引读取失败。','Firmware index unavailable.')}} <button @click="loadReleases">{{t('重试','Retry')}}</button></p>
<p v-else-if="!selectedReleases.length">{{t('所选版本和设备暂无已签名公开固件。','No signed firmware listed for this version and device.')}}</p>
<p v-for="r in selectedReleases" :key="r.tag"><a :href="repoUrl+'/releases/tag/'+encodeURIComponent(r.tag)">{{r.tag}} · {{r.edition}}</a> · <a :href="assetUrl(r.evidence)">{{t('实测记录','Validation')}}</a></p></section>
<section class="panel firmware"><h2>{{t('软件源','Package feeds')}}</h2>
<p v-if="feedError" role="alert">{{t('软件源索引读取失败。','Package feed index unavailable.')}} <button @click="loadFeeds">{{t('重试','Retry')}}</button></p>
<p v-else-if="!selectedFeeds.length">{{t('所选版本和平台暂无已签名软件源。','No signed feed listed for this version and target.')}}</p>
<p v-for="f in selectedFeeds" :key="f.tag"><a :href="feedIndex(f)">{{f.format.toUpperCase()}} · {{t('已签名索引','Signed index')}}</a> · <a :href="repoUrl+'/releases/tag/'+encodeURIComponent(f.tag)">{{f.tag}}</a></p>
<a v-if="selectedFeeds.length" :href="repoUrl+'/blob/triple/docs/openwrt.md#原生软件源'">{{t('公钥验证与安装方法','Key verification and installation')}}</a></section>
</template></template>
<style scoped>
.firmware{padding:1.3rem;margin-bottom:1.25rem}.firmware h2{margin-top:0}.choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,225px),1fr));gap:1rem}.choices label,textarea{display:block}.choices select,.choices input,textarea{width:100%;margin-top:.35rem}fieldset{margin-top:1rem;border:1px solid var(--line);display:flex;gap:.7rem;flex-wrap:wrap}fieldset label{white-space:nowrap}.firmware p{overflow-wrap:anywhere}textarea{font:inherit;padding:.5rem;margin-bottom:.6rem}
</style>
