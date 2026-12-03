<script setup lang="ts">
import { computed } from 'vue'
import ZIcon from '../components/ZIcon.vue'
import ZSection from '../components/ZSection.vue'
import ZSongList from '../components/ZSongList.vue'
import { tracks, liked } from '../stores/catalog'
import { dialog, zBtn } from '../stores/ui'
import { vtabClick, playSong } from '../lib/actions'
import { useRoute } from 'vue-router'

/**
 * 音乐库 / 我的收藏 / 我的专辑 / 最近播放（引擎 v2library 的 Vue 原位移植）。
 */
const route = useRoute()
const page = computed(() => String(route.name || 'library'))
const LABELS: Record<string, string> = { library: '音乐库', favorites: '我的收藏', history: '最近播放', albums: '我的专辑' }
const label = computed(() => LABELS[page.value] || '音乐库')
const ids = computed(() => (page.value === 'favorites' ? [...liked.value] : tracks.map((_, i) => i)))
const NAV_TABS = ['全部 (1,248)', '收藏 (268)', '歌单 (32)', '专辑 (18)', '原创作品 (126)']
const NAV_ICONS = ['music', 'heart', 'list', 'grid', 'wave']

const PLAYLIST_CARDS: Array<[string, string]> = [
  ['故乡的月光', '126 首'], ['山河与家国', '88 首'], ['古风雅韵', '64 首'],
  ['爱情絮语', '102 首'], ['人生旅途', '56 首'],
]
const ALBUM_CARDS: Array<[string, string]> = [
  ['山河赋', '原创专辑 · 12 首'], ['江南烟雨', '古风专辑 · 10 首'], ['思乡曲', '民谣专辑 · 8 首'],
  ['爱在星河', '情歌专辑 · 10 首'], ['战歌·长歌行', '史诗专辑 · 11 首'], ['四季吟', '自然风光 · 9 首'],
]
const TYPE_TABS = ['全部', '原创', 'AI创作', '翻唱', '伴奏', '纯音乐']
const THEMES = ['爱情', '思乡', '山水', '战争', '励志', '赞美']

function newPlaylist() {
  dialog('新建歌单', '<input id="playlistName" placeholder="歌单名称">' + zBtn('保存', 'playlist-save', 'check', 'primary'))
}

function go(p: string) { location.hash = p }
</script>

<template>
  <div class="z-library">
    <div class="z-library-banner">
      <h1>{{ label }}<sup>知弦</sup></h1>
      <p>收藏灵感，聆听心声，管理你的所有音乐作品</p>
    </div>
    <div class="z-library-grid">
      <div class="z-library-content">
        <div class="z-tabs">
          <button v-for="(t, i) in NAV_TABS" :key="t" :class="{ on: (page === 'favorites' ? 1 : 0) === i }" :data-idx="i" @click="vtabClick($event, 'librarynav')">
            <ZIcon :n="NAV_ICONS[i]" />{{ t }}
          </button>
        </div>
        <ZSection title="我的歌单">
          <button class="z-teal" @click="newPlaylist()"><ZIcon n="plus" />创建歌单</button>
          <a href="#playlist">查看全部 ›</a>
        </ZSection>
        <div class="z-lib-playlists">
          <a class="z-addplaylist" href="#playlist"><ZIcon n="plus" />创建歌单</a>
          <div class="z-cards z-library-cards" :style="{ '--cols': 5 }">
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
        </div>
        <ZSection title="专辑推荐">
          <a href="#albums">查看更多 ›</a>
        </ZSection>
        <div class="z-cards z-library-cards" :style="{ '--cols': 6 }">
          <article v-for="(it, i) in ALBUM_CARDS" :key="i" class="z-card">
            <div class="z-art">
              <img class="" :src="`/assets/album${i}.webp`" alt="">
              <button class="z-cardplay " :data-tip="it[0]" :aria-label="'查看 ' + it[0]" @click="playSong(i % 6, { title: it[0], art: 'album' + i })">
                <ZIcon n="play" />
              </button>
            </div>
            <div class="z-cardtext"><b>{{ it[0] }}</b><small>{{ it[1] || '' }}</small></div>
          </article>
        </div>
        <ZSection title="歌曲列表">
          <div class="z-tabs">
            <button class="on" @click="vtabClick($event, 'listview')">▤</button>
            <button @click="vtabClick($event, 'listview')">▦</button>
          </div>
          <div class="z-select z-select-sm" data-zselect data-name="__sort">
            <button type="button" class="z-select-btn" aria-label="歌曲排序" aria-haspopup="listbox" aria-expanded="false">
              <span>最近添加</span><i class="z-select-caret"></i>
            </button>
            <div class="z-select-menu" role="listbox">
              <button type="button" class="z-select-opt" role="option" data-val="最近添加" aria-selected="true">最近添加</button>
              <button type="button" class="z-select-opt" role="option" data-val="歌曲名称" aria-selected="false">歌曲名称</button>
              <button type="button" class="z-select-opt" role="option" data-val="播放最多" aria-selected="false">播放最多</button>
              <button type="button" class="z-select-opt" role="option" data-val="时长" aria-selected="false">时长</button>
            </div>
          </div>
        </ZSection>
        <ZSongList :ids="ids" :full="true" />
      </div>
      <aside class="z-filter">
        <h2><ZIcon n="sliders" /> 分类筛选</h2>
        <hr>
        <h3>音乐类型</h3>
        <div class="z-tabs">
          <button v-for="(t, i) in TYPE_TABS" :key="t" :class="{ on: i === 0 }" @click="vtabClick($event, 'type')">{{ t }}</button>
        </div>
        <h3>题材风格</h3>
        <div class="z-themegrid">
          <button v-for="(t, i) in THEMES" :key="t" :style="{ backgroundImage: `linear-gradient(90deg,#f9f2e6aa,transparent),url(assets/theme${i}.webp)` }" @click="vtabClick($event, 'themefilter')">{{ t }}</button>
        </div>
        <button class="z-outline" @click="go('discover')">更多分类<i class="zx-caret"></i></button>
      </aside>
    </div>
  </div>
</template>
