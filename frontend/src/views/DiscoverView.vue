<script setup lang="ts">
import ZSection from '../components/ZSection.vue'
import ZIcon from '../components/ZIcon.vue'
import ZSongList from '../components/ZSongList.vue'
import { vtabClick, playSong } from '../lib/actions'

/** 作品广场（引擎 v2discover 的 Vue 原位移植）。 */
const CATS = ['热门推荐', '中国风', '山水风景', '爱情', '战争史诗', '思乡怀旧', '励志', '更多']
const CAT_ICONS = ['spark', 'pen', 'wave', 'heart', 'music', 'home', 'spark', 'grid']
const ALBUM_CARDS: Array<[string, string, number]> = [
  ['月满江南', '中国风精选 · 10 首', 0],
  ['花间琴语', '古风抒情 · 8 首', 1],
  ['云岭行', '山水意境 · 12 首', 2],
  ['壮歌天下', '史诗战歌 · 10 首', 4],
  ['星河低语', '治愈轻音乐 · 8 首', 3],
]
const PLAYLIST_CARDS: Array<[string, string]> = [
  ['知弦精选', '50 首'], ['学习专注', '36 首'], ['旅途随行', '42 首'],
  ['古风国韵', '60 首'], ['疗愈放松', '40 首'],
]
</script>

<template>
  <div class="z-discover">
    <section class="z-discoverhero">
      <h1>发现音乐</h1>
      <p>在知弦，遇见更多好歌、好故事与好声音</p>
    </section>
    <div class="z-discover-cats">
      <button v-for="(t, i) in CATS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'discover')">
        <ZIcon :n="CAT_ICONS[i]" />{{ t }}
      </button>
    </div>
    <ZSection title="精选专辑">
      <a href="#albums">查看更多 ›</a>
    </ZSection>
    <div class="z-cards " :style="{ '--cols': 5 }">
      <article v-for="(it, i) in ALBUM_CARDS" :key="i" class="z-card">
        <div class="z-art">
          <img class="" :src="`/assets/album${it[2]}.webp`" alt="">
          <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(it[2] % 6, { title: it[0], art: 'album' + it[2], len: undefined })">
            <ZIcon n="play" />
          </button>
        </div>
        <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
      </article>
    </div>
    <ZSection title="精选歌单">
      <a href="#playlist">查看更多 ›</a>
    </ZSection>
    <div class="z-cards z-glasscards" :style="{ '--cols': 5 }">
      <article v-for="(it, i) in PLAYLIST_CARDS" :key="i" class="z-card">
        <div class="z-art">
          <img class="" :src="`/assets/playlist${i}.webp`" alt="">
          <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(i % 6, { title: it[0], art: 'playlist' + i })">
            <ZIcon n="play" />
          </button>
        </div>
        <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
      </article>
    </div>
    <ZSection title="大家都在听"></ZSection>
    <ZSongList :ids="[0, 1, 2, 3, 4, 5]" />
  </div>
</template>
