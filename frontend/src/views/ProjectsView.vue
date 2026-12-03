<script setup lang="ts">
import ZIcon from '../components/ZIcon.vue'
import ZWorkbench from '../components/ZWorkbench.vue'
import { tracks } from '../stores/catalog'

/** 我的作品（引擎 projects() 的 Vue 原位移植，DOM 与类名逐字一致）。 */
const FILTERS = ['全部工程', '草稿', '已完成']
const cards = tracks.slice(0, 3).map((t, i) => ({ t, i }))

function go(to: string) { location.hash = to }
</script>

<template>
  <ZWorkbench page="projects">
    <section class="banner"><h1>我的作品</h1><p>管理原创歌曲、草稿和版本工程。</p></section>
    <section class="panel">
      <h2>创作工程</h2>
      <div class="row between">
        <div class="tabs" data-group="projects">
          <button v-for="(t, i) in FILTERS" :key="t" :class="{ selected: i === 0 }" :data-action="'chip:projects:' + t">{{ t }}</button>
        </div>
        <button class="primary" data-action="go:create" @click="go('create')"><ZIcon n="plus" />新建项目</button>
      </div>
      <div class="grid3">
        <article v-for="c in cards" :key="c.i" class="music-card">
          <div class="art"><img :src="'/assets/cover' + c.i + '.webp'" alt=""></div>
          <div class="info">
            <h3>{{ c.t }}</h3>
            <p class="muted">示例工程 · V0{{ 3 - c.i }}</p>
            <br>
            <button class="primary" data-action="go:studio" @click="go('studio')"><ZIcon n="studio" />打开工作站</button>
          </div>
        </article>
      </div>
    </section>
  </ZWorkbench>
</template>
