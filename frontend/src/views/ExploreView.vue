<script setup lang="ts">
import ZHero from '../components/ZHero.vue'
import ZSection from '../components/ZSection.vue'
import ZIcon from '../components/ZIcon.vue'
import ZSongList from '../components/ZSongList.vue'
import { vtabClick, playSong, toggleLike, demoToast } from '../lib/actions'
import { dialog, zBtn } from '../stores/ui'

function newPlaylist() {
  dialog('新建歌单', '<input id="playlistName" placeholder="歌单名称">' + zBtn('保存', 'playlist-save', 'check', 'primary'))
}

function go(p: string) { location.hash = p }

/** 浅色探索（引擎 v2explore 的 Vue 原位移植）。 */
const OVERLAY_CARDS: Array<[string, string]> = [
  ['国风新韵', '28.6万'], ['山水寄情', '19.4万'], ['史诗悲壮', '12.7万'],
  ['情歌心语', '36.2万'], ['思乡故园', '18.9万'], ['壮志征途', '17.6万'],
]
const SORT_TABS = ['精选推荐', '最新发布', '最受欢迎']
const CREATION_INFO: Array<[string, string]> = [
  ['题材', '家国 · 山河'], ['风格', '国风 · 史诗'], ['调性', 'D大调'], ['BPM', '88'], ['时长', '04:32'],
]
</script>

<template>
  <div class="z-explore-grid">
    <div class="z-explore-main">
      <ZHero light />
      <ZSection title="为你推荐">
        <div class="z-tabs">
          <button v-for="(t, i) in ['推荐歌单', '适合你唱', '热门原创', '国风雅韵', '情感故事']" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'recommend')">{{ t }}</button>
        </div>
        <a href="#discover">更多 ›</a>
      </ZSection>
      <div class="z-cards z-overlay-cards" :style="{ '--cols': 6 }">
        <article v-for="(it, i) in OVERLAY_CARDS" :key="i" class="z-card">
          <div class="z-art">
            <img class="" :src="`/assets/light${i}.webp`" alt="">
            <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(i % 6, { title: it[0], art: 'light' + i })">
              <ZIcon n="play" />
            </button>
          </div>
          <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
        </article>
      </div>
      <ZSection title="推荐歌曲">
        <div class="z-tabs">
          <button v-for="(t, i) in SORT_TABS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'sort')">{{ t }}</button>
        </div>
      </ZSection>
      <ZSongList :ids="[0, 1, 2, 3]" />
    </div>
    <aside class="z-album-detail">
      <div class="z-record-small"><div class="z-disc"></div><img class="" src="/assets/album-light.webp" alt=""></div>
      <h2>山河远歌 <em>原创</em></h2>
      <small>知弦AI | 国风 · 史诗</small>
      <div class="z-album-actions">
        <button class="z-play" @click="playSong(0, { title: '山河远歌', art: 'related0', len: '04:32' })"><ZIcon n="play" /></button>
        <button class="z-mini" @click="toggleLike(0)"><ZIcon n="heart" /></button>
        <button class="z-mini" @click="demoToast('export')"><ZIcon n="download" /></button>
        <button class="z-mini" @click="newPlaylist()"><ZIcon n="list" /></button>
        <button class="z-mini" @click="go('player')"><ZIcon n="arrow" /></button>
      </div>
      <hr>
      <h3>歌词摘录</h3>
      <p>山河万里入长歌，风起云涌少年行，<br>踏遍千峰与万壑，心中依旧是苍生……</p>
      <hr>
      <h3>创作信息</h3>
      <p v-for="[k, v] in CREATION_INFO" :key="k"><em>{{ k }}</em> {{ v }}</p>
      <div class="z-detail-art"></div>
    </aside>
  </div>
</template>
