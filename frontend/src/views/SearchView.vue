<script setup lang="ts">
import { computed } from 'vue'
import ZIcon from '../components/ZIcon.vue'
import ZSongList from '../components/ZSongList.vue'
import { tracks, genres, searchText } from '../stores/catalog'
import { vtabClick } from '../lib/actions'

/** 搜索结果（引擎 v2searchPage 的 Vue 原位移植）。 */
const KIND_TABS = ['全部', '歌曲', '歌单', '专辑', '创作者', '用户']

const ids = computed(() => {
  const s = searchText.value
  let list = tracks.map((_, i) => i).filter((i) => !s || tracks[i].includes(s) || genres[i].includes(s))
  if (s === '高山流水') list = [0]
  return list
})

function submitSearch(e: Event) {
  const input = (e.target as HTMLFormElement).querySelector('input')
  searchText.value = (input?.value || '').trim()
}
</script>

<template>
  <div class="z-searchpage">
    <h1>搜索结果</h1>
    <form id="v2searchmain" class="z-search-large" @submit.prevent="submitSearch">
      <ZIcon n="search" />
      <input id="v2querymain" :value="searchText" placeholder="搜索歌曲、风格、创作者">
      <button class="z-teal">搜索</button>
    </form>
    <div class="z-tabs">
      <button v-for="(t, i) in KIND_TABS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'searchkind')">{{ t }}</button>
    </div>
    <div class="z-section">
      <h2>共找到 {{ ids.length }} 首歌曲</h2>
      <small>本地示例数据</small>
    </div>
    <ZSongList :ids="ids" />
  </div>
</template>
