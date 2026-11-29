<script setup lang="ts">
import { computed, nextTick, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowUpRight, Check, Copy, HardDrive, Layers, ShieldCheck } from '@lucide/vue'
import { buildErrors, buildQuery, choices, defaults, issueUrl, readBuild } from '../builder'
import { repoUrl, t } from '../state'

const route = useRoute()
const router = useRouter()
const form = reactive({ ...defaults })
const copyState = ref<'idle' | 'copied' | 'manual'>('idle')
const manualLink = ref<HTMLInputElement>()
const errors = computed(() => buildErrors(form))
const valid = computed(() => Object.keys(errors.value).length === 0)
const requestUrl = computed(() => valid.value ? issueUrl(repoUrl, form) : '')
const shareUrl = computed(() => {
  if (!valid.value) return ''
  const link = router.resolve({ path: route.path, query: buildQuery(form) })
  return new URL(link.href, window.location.href).href
})
const channels = computed(() => ({
  stable: t('最新正式版', 'Latest stable'), longterm: t('长期支持版', 'Longterm'),
  mainline: t('上游主线', 'Mainline'), exact: t('指定正式版本', 'Exact release'),
}))
const errorText = computed(() => ({
  choice: t('请选择列表中的一个选项。', 'Choose one of the listed options.'),
  exact: t('输入 Linux 3 及之后的正式版本，如 6.12 或 6.12.30。', 'Enter a final release from Linux 3 onward, such as 6.12 or 6.12.30.'),
  versionChannel: t('仅指定版本通道可填写版本号。清空此项或切换通道。', 'Clear the version or select the exact release channel.'),
  series: t('使用两个数字指定系列，如 6.12。', 'Use a major.minor series, such as 6.12.'),
  seriesChannel: t('仅长期支持通道可锁定系列。清空此项或切换通道。', 'Clear the series or select the longterm channel.'),
}))
const selectedTarget = computed(() => form.arch === 'all' ? 'AMD64 + ARM64' : form.arch.toUpperCase())
const selectedVersion = computed(() => form.channel === 'exact' ? form.version :
  form.channel === 'longterm' && form.lts_series ? 'LTS ' + form.lts_series : channels.value[form.channel as keyof typeof channels.value])

watch(() => route.query, (query) => Object.assign(form, readBuild(query)), { immediate: true })
watch(form, () => { copyState.value = 'idle' })
function changeChannel(event: Event) {
  form.channel = (event.target as HTMLSelectElement).value
  if (form.channel !== 'exact') form.version = ''
  if (form.channel !== 'longterm') form.lts_series = ''
}
async function copyLink() {
  if (!valid.value) return
  try {
    await navigator.clipboard.writeText(shareUrl.value)
    copyState.value = 'copied'
  } catch {
    copyState.value = 'manual'
    await nextTick()
    manualLink.value?.focus()
    manualLink.value?.select()
  }
}
</script>

<template>
  <div class="builder-view">
    <header>
      <h1>{{ t('申请构建内核', 'Request a kernel build') }}</h1>
      <p class="muted">{{ t('选择版本与目标平台。维护者批准后，可在同一条 GitHub Issue 查看进度并下载验证产物。',
        'Choose a release and target platform. After a maintainer approves, follow the build and download its verified artifacts in the same GitHub issue.') }}</p>
    </header>
    <div class="builder-layout">
      <section class="panel builder-panel" aria-labelledby="build-options">
        <div class="panel-head"><h2 id="build-options">{{ t('构建参数', 'Build parameters') }}</h2></div>
        <form class="form-grid" @submit.prevent>
          <label class="field" for="build-channel">
            <span>{{ t('版本通道', 'Release channel') }}</span>
            <select id="build-channel" :value="form.channel" :aria-invalid="!!errors.channel" @change="changeChannel">
              <option v-for="channel in choices.channel" :key="channel" :value="channel">{{ channels[channel] }} · {{ channel }}</option>
            </select>
            <small v-if="errors.channel" class="builder-error">{{ errorText[errors.channel] }}</small>
          </label>
          <label class="field" for="build-arch">
            <span>{{ t('目标架构', 'Architecture') }}</span>
            <select id="build-arch" v-model="form.arch" :aria-invalid="!!errors.arch">
              <option value="all">{{ t('双架构（AMD64 与 ARM64）', 'Both (AMD64 and ARM64)') }}</option>
              <option value="amd64">AMD64 (x86_64)</option><option value="arm64">ARM64 (aarch64)</option>
            </select>
            <small v-if="errors.arch" class="builder-error">{{ errorText[errors.arch] }}</small>
          </label>
          <label v-if="form.channel === 'exact' || form.version" class="field builder-wide" for="build-version">
            <span>{{ t('完整版本号', 'Exact release version') }}</span>
            <input id="build-version" v-model.trim="form.version" placeholder="6.12.30" autocomplete="off"
              :aria-invalid="!!errors.version" aria-describedby="build-version-note">
            <small id="build-version-note" :class="errors.version ? 'builder-error' : 'muted'">
              {{ errors.version ? errorText[errors.version] : t('构建时验证该版本的上游归档签名。', 'The build verifies the archive signature for this exact version.') }}
            </small>
          </label>
          <label v-if="form.channel === 'longterm' || form.lts_series" class="field builder-wide" for="build-series">
            <span>{{ t('锁定 LTS 系列（可选）', 'Pin an LTS series (optional)') }}</span>
            <input id="build-series" v-model.trim="form.lts_series" placeholder="6.12" autocomplete="off"
              :aria-invalid="!!errors.lts_series" aria-describedby="build-series-note">
            <small id="build-series-note" :class="errors.lts_series ? 'builder-error' : 'muted'">
              {{ errors.lts_series ? errorText[errors.lts_series] : t('留空跟踪最新 LTS，填写系列则跟踪该系列维护中的最新修订。', 'Leave empty for the latest LTS, or enter a maintained series to follow its newest revision.') }}
            </small>
          </label>
          <label class="field" for="build-profile">
            <span>{{ t('内核配置', 'Configuration profile') }}</span>
            <select id="build-profile" v-model="form.profile" :aria-invalid="!!errors.profile">
              <option value="generic">Generic · {{ t('通用', 'General purpose') }}</option>
              <option value="balanced">Balanced · {{ t('常见硬件', 'Common hardware') }}</option>
              <option value="minimal">Minimal · {{ t('精简', 'Minimal VM') }}</option>
            </select>
            <small v-if="errors.profile" class="builder-error">{{ errorText[errors.profile] }}</small>
          </label>
          <label class="field" for="build-compiler">
            <span>{{ t('编译工具链', 'Compiler toolchain') }}</span>
            <select id="build-compiler" v-model="form.compiler" :aria-invalid="!!errors.compiler">
              <option value="gcc">GCC</option><option value="clang">LLVM / Clang</option><option value="kernel-clang">kernel.org LLVM (PGO)</option>
            </select>
            <small v-if="errors.compiler" class="builder-error">{{ errorText[errors.compiler] }}</small>
          </label>
          <label class="field builder-wide" for="build-cache">
            <span>{{ t('源码与编译缓存', 'Source and compiler cache') }}</span>
            <select id="build-cache" v-model="form.cache" :aria-invalid="!!errors.cache">
              <option value="true">{{ t('启用缓存', 'Use cache') }}</option>
              <option value="false">{{ t('从头编译', 'Build without cache') }}</option>
            </select>
            <small v-if="errors.cache" class="builder-error">{{ errorText[errors.cache] }}</small>
          </label>
        </form>
        <div class="builder-scenarios">
          <h3>{{ t('按使用场景选配置', 'Choose a profile by use case') }}</h3>
          <div class="builder-picks">
            <button class="button" type="button" :aria-pressed="form.profile === 'generic'" @click="form.profile = 'generic'">
              <HardDrive :size="17" aria-hidden="true" />
              <span>{{ t('桌面或物理服务器', 'Desktop or physical server') }} <small>Generic</small></span>
            </button>
            <button class="button" type="button" :aria-pressed="form.profile === 'minimal'" @click="form.profile = 'minimal'">
              <Layers :size="17" aria-hidden="true" />
              <span>{{ t('VirtIO 虚拟机', 'VirtIO virtual machine') }} <small>Minimal</small></span>
            </button>
          </div>
        </div>
      </section>

      <section class="panel builder-panel builder-summary" aria-labelledby="build-review">
        <div class="panel-head"><h2 id="build-review">{{ t('构建申请', 'Build request') }}</h2></div>
        <div class="summary-body">
          <dl>
            <div><dt>{{ t('内核', 'Kernel') }}</dt><dd>{{ selectedVersion || '—' }}</dd></div>
            <div><dt>{{ t('目标', 'Target') }}</dt><dd>{{ selectedTarget || '—' }}</dd></div>
            <div><dt>{{ t('配置', 'Profile') }}</dt><dd>{{ form.profile }}</dd></div>
            <div><dt>{{ t('工具链', 'Toolchain') }}</dt><dd>{{ form.compiler.toUpperCase() }}</dd></div>
            <div><dt>{{ t('缓存', 'Cache') }}</dt><dd>{{ form.cache === 'true' ? t('启用', 'On') : t('关闭', 'Off') }}</dd></div>
          </dl>
          <div class="builder-gates">
            <p><ShieldCheck :size="17" aria-hidden="true" />{{ t('强制验证上游签名', 'Upstream signature required') }}</p>
            <p><Check :size="17" aria-hidden="true" />{{ t('强制 QEMU 启动测试', 'QEMU boot test required') }}</p>
          </div>
          <a v-if="valid" class="button primary" :href="requestUrl" target="_blank" rel="noopener noreferrer">
            {{ t('前往 GitHub 申请构建', 'Request build on GitHub') }}<ArrowUpRight :size="16" aria-hidden="true" />
          </a>
          <button v-else class="button primary" disabled>{{ t('前往 GitHub 申请构建', 'Request build on GitHub') }}</button>
          <button class="button" :disabled="!valid" type="button" @click="copyLink">
            <Copy :size="15" aria-hidden="true" />{{ t('复制配置链接', 'Copy configuration link') }}
          </button>
          <p class="muted builder-feedback" role="status">
            <template v-if="!valid">{{ t('请检查标出的字段。', 'Check the highlighted fields.') }}</template>
            <template v-else-if="copyState === 'copied'">{{ t('配置链接已复制。', 'Configuration link copied.') }}</template>
            <template v-else-if="copyState === 'manual'">{{ t('请复制下方链接。', 'Copy the link below.') }}</template>
          </p>
          <input v-if="copyState === 'manual'" ref="manualLink" readonly :value="shareUrl" :aria-label="t('配置分享链接', 'Shareable configuration URL')">
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.builder-view { display:grid; gap:1.5rem; }
.builder-view header p { max-width:72ch; margin-top:.45rem; }
.builder-layout { display:grid; grid-template-columns:minmax(0, 1.8fr) minmax(240px, .9fr); gap:1.25rem; align-items:start; }
.builder-layout > .builder-panel { min-width:0; margin:0; }
.builder-panel .form-grid, .summary-body { padding:1.2rem; }
.builder-wide { grid-column:1 / -1; }
.builder-error { color:var(--ink); border-inline-start:2px solid #b95d45; padding-inline-start:.5rem; }
.builder-panel [aria-invalid=true] { border-color:#b95d45; }
.builder-scenarios { padding:1rem 1.2rem 1.2rem; border-top:1px solid var(--line); }
.builder-scenarios h3 { font-size:1rem; margin:0 0 .75rem; }
.builder-picks { display:flex; flex-wrap:wrap; gap:.5rem; }
.builder-picks .button { text-align:start; }
.builder-picks small { display:block; opacity:.7; }
.builder-picks button[aria-pressed=true] { outline:2px solid currentColor; outline-offset:-2px; }
.builder-summary dl { margin:0 0 1rem; }
.builder-summary dl div { display:flex; justify-content:space-between; align-items:baseline; gap:.75rem; padding:.5rem 0; }
.builder-summary dt { opacity:.72; }
.builder-summary dd { margin:0; font-weight:600; overflow-wrap:anywhere; }
.builder-gates { margin:1rem 0; padding:.65rem 0; border-block:1px solid var(--line, currentColor); }
.builder-gates p { display:flex; align-items:center; gap:.5rem; margin:.35rem 0; }
.summary-body > .button { display:flex; justify-content:center; width:100%; margin-top:.55rem; }
.builder-feedback:not(:empty) { margin-top:.7rem; }
.builder-summary input { width:100%; }
.builder-feedback:empty { display:none; }
@media(max-width:780px) { .builder-layout { grid-template-columns:minmax(0,1fr); } }
</style>
