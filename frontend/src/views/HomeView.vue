<script setup lang="ts">
import ZIcon from '../components/ZIcon.vue'
import ZHero from '../components/ZHero.vue'
import ZFeatures from '../components/ZFeatures.vue'
import ZSection from '../components/ZSection.vue'
import { vtabClick, playSong, toggleLike, vrefreshClick } from '../lib/actions'

/**
 * 首页（引擎 v2home 的 Vue 原位移植，DOM 与类名逐字一致）。
 */
const RECO_CARDS: Array<[string, string, number, string]> = [
  ['春江花月夜', '知弦AI · 古风', 0, '03:42'],
  ['山居听雨', '清风子 · 国风', 1, '04:05'],
  ['远方的家', '知弦AI · 思乡', 2, '03:28'],
  ['长安雪', '墨云客 · 古风', 3, '04:18'],
  ['星河入梦', '知弦AI · 治愈', 4, '04:06'],
]
const PALE_CARDS: Array<[string, string, number]> = [
  ['国风雅韵', '古风 | 诗意 | 意境', 5],
  ['山水吟唱', '自然 | 风景 | 旅行', 6],
  ['情歌物语', '爱情 | 陪伴 | 告白', 7],
  ['家国壮歌', '战争 | 史诗 | 热血', 8],
  ['思乡记', '乡愁 | 亲情 | 回忆', 9],
]
const PALE_STATS = ['268.4万', '193.7万', '321.0万', '148.6万', '217.3万']
const RANK = ['知音未晚', '高山流水', '故乡的月', '江南烟雨', '一念长安']
const RANK_STATS = ['125.6', '98.2', '87.9', '76.3', '63.8']
const RECO_TABS = ['精选推荐', '新歌上架', '国风古韵', '情感抒怀', '治愈放松']
</script>

<template>
  <ZHero />
  <ZFeatures />

  <div class="z-home-grid">
    <div class="z-home-left">
      <ZSection title="为你推荐">
        <div class="z-tabs">
          <button v-for="(t, i) in RECO_TABS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'recommend')">{{ t }}</button>
        </div>
        <button class="z-plain" @click="vrefreshClick()"><ZIcon n="clock" />换一批</button>
      </ZSection>
      <div class="z-cards " :style="{ '--cols': 5 }">
        <article v-for="(it, i) in RECO_CARDS" :key="i" class="z-card">
          <div class="z-art">
            <img class="" :src="`/assets/dark${it[2]}.webp`" alt="">
            <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(it[2] % 6, { title: it[0], art: 'dark' + it[2], len: it[3] })">
              <ZIcon n="play" />
            </button>
            <small class="z-cardbadge">{{ it[3] }}</small>
          </div>
          <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
        </article>
      </div>
      <ZSection title="精选推荐">
        <a href="#discover">查看更多 ›</a>
      </ZSection>
      <div class="z-cards z-pale-cards" :style="{ '--cols': 5 }">
        <article v-for="(it, i) in PALE_CARDS" :key="i" class="z-card">
          <div class="z-art">
            <img class="" :src="`/assets/dark${it[2]}.webp`" alt="">
            <button class="z-cardplay z-statplay" :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(it[2] % 6, { title: it[0], art: 'dark' + it[2] })">
              <ZIcon n="play" />{{ PALE_STATS[i] }}
            </button>
          </div>
          <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
        </article>
      </div>
    </div>
    <aside class="z-ranking">
      <ZSection title="热门歌曲榜" icon="flame">
        <div class="z-tabs">
          <button v-for="(t, i) in ['周榜', '月榜', '总榜']" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'rank')">{{ t }}</button>
        </div>
      </ZSection>
      <div v-for="(s, i) in RANK" :key="s" class="z-rank-row">
        <span class="z-rankno">{{ i + 1 }}</span>
        <img class="" :src="`/assets/related${i}.webp`" alt="">
        <div><b>{{ s }}</b><small>知弦AI</small></div>
        <span class="z-rank-stat">▷ {{ RANK_STATS[i] }}万</span>
        <button class="z-plain" @click="toggleLike(i)"><ZIcon n="heart" /></button>
      </div>
      <div class="z-rank-art"></div>
    </aside>
  </div>
</template>
