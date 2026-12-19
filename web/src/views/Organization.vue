<script setup lang="ts">
import { computed, ref } from 'vue'
import catalog from '../../../configs/platform/catalog.json'
import { t } from '../state'

const search = ref('')
const matches = computed(() => {
  const term = search.value.trim().toLowerCase()
  return catalog.filter(row => (row.repo + ' ' + row.summary).toLowerCase().includes(term))
})
</script>

<template>
  <section class="panel">
    <h2>LinuxKernelBuilder</h2>
    <p><a href="https://github.com/LinuxKernelBuilder/linux-orchestrator/actions">{{ t('打开跨仓库调度记录', 'Open platform workflow runs') }}</a></p>
    <label for="repository-search">{{ t('查找项目', 'Find a project') }}</label>
    <input id="repository-search" v-model="search" type="search">
    <p role="status">{{ matches.length }} / {{ catalog.length }}</p>
    <ul>
      <li v-for="row in matches" :key="row.repo">
        <a :href="'https://github.com/' + row.repo">{{ row.repo }}</a>
        <p>{{ row.summary }}</p>
        <a :href="'https://github.com/' + row.repo + '/actions'">{{ t('运行记录', 'Workflow runs') }}</a>
      </li>
    </ul>
  </section>
</template>
<style scoped>
input { display: block; width: min(100%, 32rem); margin-top: .4rem }
ul { list-style: none; padding: 0; display: grid; gap: 1rem; grid-template-columns: repeat(auto-fit, minmax(min(100%, 22rem), 1fr)) }
li { padding: 1rem; border: 1px solid var(--border, #89929b); border-radius: .5rem; overflow-wrap: anywhere }
</style>
