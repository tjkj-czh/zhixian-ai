<script setup lang="ts">
import ZIcon from '../components/ZIcon.vue'
import { dialog, zBtn } from '../stores/ui'
import { vtabClick, playSong } from '../lib/actions'

/** 我的歌单（引擎 v2playlist 的 Vue 原位移植）。 */
const CARDS: Array<[string, string, number, string]> = [
  ['我喜欢的音乐', '收藏的心动旋律', 0, '128 首'],
  ['原创作品集', '我的 AI 原创歌曲', 1, '36 首'],
  ['思乡吟', '故乡 · 亲情 · 家国', 2, '42 首'],
  ['烽火长歌', '战争 · 家国 · 壮怀', 6, '28 首'],
  ['山水长吟', '自然 · 风景 · 游历', 5, '50 首'],
  ['情丝如弦', '爱情 · 思念 · 守候', 0, '31 首'],
]

function newPlaylist() {
  dialog('新建歌单', '<input id="playlistName" placeholder="歌单名称">' + zBtn('保存', 'playlist-save', 'check', 'primary'))
}
</script>

<template>
  <div class="z-playlist">
    <div class="z-section">
      <h1>我的歌单</h1>
      <small>共 6 个歌单</small>
      <button class="z-outline" @click="newPlaylist()"><ZIcon n="plus" />新建歌单</button>
      <div class="z-tabs">
        <button @click="vtabClick($event, 'listview')">▤</button>
        <button class="on" @click="vtabClick($event, 'listview')">▦</button>
      </div>
    </div>
    <div class="z-playlist-grid">
      <article v-for="[t, d, i, n] in CARDS" :key="t + d" class="z-playlist-card">
        <div class="z-art">
          <img class="" :src="`/assets/related${i}.webp`" alt="">
          <span class="z-cardbadge">▷ {{ n }}</span>
        </div>
        <div class="z-cardtext">
          <b>{{ t }}</b><small>{{ d }}</small>
          <button class="z-plain" @click="playSong(i % 6, { title: t, art: 'related' + i })"><ZIcon n="more" /></button>
        </div>
      </article>
    </div>
  </div>
</template>
