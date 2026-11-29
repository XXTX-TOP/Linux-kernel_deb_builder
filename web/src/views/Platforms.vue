<script setup lang="ts">
import {computed,onMounted,ref,watch} from 'vue'
import {repository,repoUrl,t} from '../state'
import targets from '../../../configs/distributions/targets.json'
import snapshots from '../../../configs/distributions/vendor-snapshots/index.json'
const configFiles=import.meta.glob<string>('../../../configs/distributions/vendor-snapshots/*/*.config',{eager:true,query:'?url',import:'default'})
const operation=ref('upstream'), distro=ref('upstream'), arch=ref('all'), hardware=ref('generic')
const vendorConfigs=computed(()=>snapshots.configs.filter(row=>
  row.distribution===distro.value && (arch.value==='all' || row.architecture===arch.value)))
function configFile(file:string){return configFiles['../../../configs/distributions/vendor-snapshots/'+file]}
const format=ref('all'), version=ref(''), source=ref(''), copied=ref(false)
const domestic=Object.keys(targets)
const distros=computed(()=>operation.value==='upstream'?['upstream',...domestic]:domestic)
const stored=targets as Record<string,{images:Record<string,string>}>
const arches=computed(()=>operation.value==='cross'?['riscv64','loong64']:
  operation.value==='formats'&&format.value==='pacman'?['amd64']:
  ['upstream','vendor','verify'].includes(operation.value)&&stored[distro.value]?Object.keys(stored[distro.value].images):['all','amd64','arm64'])
const vendors:Record<string,string[]>={amd64:['hygon','zhaoxin'],arm64:['phytium','kunpeng','cix'],riscv64:['xuantie','spacemit'],loong64:['loongson']}
const hardwareList=computed(()=>['generic',...(vendors[arch.value]||[])])
watch(distros,rows=>{if(!rows.includes(distro.value))distro.value=rows[0]},{immediate:true})
watch(arches,rows=>{if(!rows.includes(arch.value))arch.value=rows[0]},{immediate:true})
watch(hardwareList,rows=>{if(!rows.includes(hardware.value))hardware.value='generic'})
type Product={tag:string;version:string;metadata:string;packages:{name:string;url:string}[]}
const products=ref<Product[]>([]), catalogError=ref(false)
onMounted(async()=>{try{const r=await fetch(import.meta.env.BASE_URL+'api/v1/formats.json');if(!r.ok)throw Error(); products.value=(await r.json()).items}catch{catalogError.value=true}})
const workflows:Record<string,string>={upstream:'build.yml',cross:'cross-kernel.yml',vendor:'vendor-kernel.yml',verify:'distribution-packages.yml',formats:'formats.yml',boot:'boot-images.yml'}
const args=computed(()=>{
 const op=operation.value, a:Record<string,string>={}
 if(op==='upstream'||op==='cross'){
   if(version.value&&!/^\d+\.\d+(\.\d+)?$/.test(version.value))return
   a.architecture=arch.value;a.hardware=hardware.value
   if(op==='upstream'){a.distribution=distro.value;a.channel=version.value?'exact':'stable'}
   if(version.value)a.version=version.value
 }else if(op==='vendor'){a.distribution=distro.value;a.architecture=arch.value;a.operation='build'}
 else{
   if(!/^(kernel-v\d+\.\d+(\.\d+)?-r[1-9]\d*|run:[1-9]\d*)$/.test(source.value))return
   a[op==='boot'?'source':'source_ref']=source.value;a[op==='boot'?'arch':'architecture']=arch.value;a.profile='generic'
   if(op==='formats')a.format=format.value
   if(op==='verify')a.distribution=distro.value
 }
 return a
})
const command=computed(()=>args.value?'gh workflow run '+workflows[operation.value]+' -R '+repository+' --ref triple '+Object.entries(args.value).map(([k,v])=>'-f '+k+'='+v).join(' '):'')
watch(command,()=>{copied.value=false})
async function copy(){try{await navigator.clipboard.writeText(command.value);copied.value=true}catch{document.querySelector('textarea')?.select()}}
</script>
<template>
<div class="heading"><div><h1>{{t('发行版与硬件','Distributions and hardware')}}</h1><p>{{t('选择软件来源、硬件架构和分发格式，调用对应的构建或安装验证流程。','Select sources, architecture and delivery format to build or verify packages.')}}</p></div><a :href="repoUrl+'/actions/workflows/'+workflows[operation]" class="button">GitHub Actions ↗</a></div>
<section class="panel platform"><div class="grid">
<label>{{t('操作','Operation')}}<select v-model="operation" :aria-label="t('操作','Operation')"><option value="upstream">{{t('上游内核与硬件配置','Upstream kernel and hardware')}}</option><option value="vendor">{{t('厂商原生源码构建','Vendor source build')}}</option><option value="verify">{{t('国产发行版安装验证','Distribution installation test')}}</option><option value="cross">RISC-V / LoongArch</option><option value="formats">RPM / Pacman / TAR</option><option value="boot">UKI / QCOW2</option></select></label>
<label v-if="['upstream','vendor','verify'].includes(operation)">{{t('发行版','Distribution')}}<select v-model="distro" :aria-label="t('发行版','Distribution')"><option v-for="d in distros" :key="d">{{d}}</option></select></label>
<label v-if="operation==='formats'">{{t('格式','Format')}}<select v-model="format" :aria-label="t('格式','Format')"><option v-for="f in ['all','rpm','pacman','tar']" :key="f">{{f}}</option></select></label>
<label>{{t('处理器架构','Architecture')}}<select v-model="arch" :aria-label="t('处理器架构','Architecture')"><option v-for="a in arches" :key="a">{{a}}</option></select></label>
<label v-if="['upstream','cross'].includes(operation)">{{t('硬件配置','Hardware profile')}}<select v-model="hardware" :aria-label="t('硬件配置','Hardware profile')"><option v-for="h in hardwareList" :key="h">{{h}}</option></select></label>
<label v-if="['upstream','cross'].includes(operation)">{{t('内核版本','Kernel version')}}<input v-model="version" :placeholder="t('留空跟随最新稳定版','Empty for latest stable')"></label>
<label v-if="['formats','boot','verify'].includes(operation)">{{t('已验证构建或发行标签','Verified run or release')}}<input v-model="source" placeholder="kernel-v7.3.6-r1079"></label>
</div><textarea readonly :value="command" rows="3" :aria-label="t('运行命令','Workflow command')"></textarea>
<button :disabled="!command" @click="copy">{{copied?t('已复制','Copied'):t('复制命令','Copy command')}}</button></section>
<section v-if="['upstream','vendor','verify'].includes(operation) && distro!=='upstream'" class="panel platform">
<h2>{{t('厂商内核配置','Vendor kernel configuration')}}</h2>
<p v-if="!vendorConfigs.length">{{t('该架构尚无已核对的厂商配置。','No verified vendor configuration for this architecture yet.')}}</p>
<div v-for="row in vendorConfigs" :key="row.file"><p><strong>{{row.kernelrelease}}</strong> · {{row.architecture}} · {{row.source_package}} {{row.source_version}}</p>
<p><a :href="configFile(row.file)" :download="row.distribution+'-'+row.architecture+'.config'">{{t('下载厂商配置','Download vendor config')}}</a> · <a :href="row.evidence">{{t('上游签名及提取记录','Archive signature and extraction log')}}</a></p><p>SHA-256 <code>{{row.sha256}}</code></p></div>
</section>
<section class="panel platform"><h2>{{t('已签名多格式发行','Signed format releases')}}</h2>
<p v-if="catalogError">{{t('暂时无法加载签名软件源索引。','Signed package index unavailable.')}} <a :href="repoUrl+'/releases'">GitHub Releases</a></p>
<p v-else-if="!products.length">{{t('当前索引尚无正式多格式发行。','No published format releases in this index yet.')}}</p>
<details v-for="p in products" :key="p.tag"><summary>{{p.tag}}</summary><p><a :href="p.metadata+'/xxtx-amd64.repo'">DNF · amd64</a> · <a :href="p.metadata+'/xxtx-arm64.repo'">DNF · arm64</a> · <a :href="p.metadata+'/pacman.conf'">Pacman · x86_64</a></p><p v-for="f in p.packages" :key="f.name"><a :href="f.url">{{f.name}}</a></p></details></section>
</template>
<style scoped>.platform{padding:1.2rem;margin-bottom:1rem}.platform .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:1rem}.platform select,.platform input,.platform textarea{display:block;width:100%;margin-top:.4rem}.platform textarea{margin:1rem 0}.platform p{overflow-wrap:anywhere}</style>
