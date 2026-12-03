<script setup lang="ts">
import { computed } from 'vue'
import ZIcon from './ZIcon.vue'
import { tracks, genres, lengths, liked } from '../stores/catalog'
import { song } from '../stores/player'
import { playSong, toggleLike, demoToast } from '../lib/actions'

/**
 * 歌曲列表（引擎 v2songlist 的 Vue 原位移植，DOM 与类名逐字一致）。
 */
const props = withDefaults(defineProps<{
  ids?: number[]
  full?: boolean
}>(), {
  ids: () => [0, 1, 2, 3, 4, 5],
  full: false,
})

const DESCRIPTIONS = ['万里山河入我歌，风起云涌少年行。', '一轮故乡月，照我行远人。', '风过江南水，梦回旧时舟。', '一声战鼓起，热血照山河。', '温暖的家乡', '星光相伴']

const list = computed(() => props.ids.map((i, j) => ({
  i, j,
  track: tracks[i],
  genre: genres[i],
  len: lengths[i],
  desc: DESCRIPTIONS[i] ?? '',
  descParts: genres[i].split(' · '),
  current: i === song.value,
  isLiked: liked.value.has(i),
})))
</script>

<template>
  <div class="z-songtable">
    <div class="z-tr z-th">
      <span>#</span><span>歌曲</span><span>歌手</span><span>{{ full ? '专辑' : '风格' }}</span><span>时长</span><span>{{ full ? '创建来源' : '热度' }}</span><span>操作</span>
    </div>
    <div v-for="row in list" :key="row.i" class="z-tr" :class="{ current: row.current }">
      <span>{{ row.j + 1 }}</span>
      <div class="z-trackname">
        <button class="z-mini" :data-title="row.track" :data-art="`related${row.i}`" :data-len="row.len" :aria-label="'播放 ' + row.track" @click="playSong(row.i, { title: row.track, art: 'related' + row.i, len: row.len })"><ZIcon n="play" /></button>
        <img class="" :src="`/assets/related${row.i}.webp`" alt="">
        <div>
          <b><a href="#player" @click.prevent="playSong(row.i, { title: row.track, art: 'related' + row.i, len: row.len })">{{ row.track }}</a></b>
          <small>{{ row.desc }}</small>
        </div>
      </div>
      <span>知弦AI</span>
      <span class="z-tags">
        <template v-if="full">{{ row.descParts[0] }}</template>
        <template v-else><em v-for="s in row.descParts" :key="s">{{ s }}</em></template>
      </span>
      <span>{{ row.len }}</span>
      <span><em v-if="full">AI创作</em><template v-else>▂ ▄ ▆ ▇</template></span>
      <span class="z-rowactions">
        <button class="z-plain" @click="toggleLike(row.i)"><ZIcon v-if="!row.isLiked" n="heart" /><template v-else>♥</template></button>
        <button class="z-plain" @click="demoToast('export')"><ZIcon n="download" /></button>
        <button class="z-plain" @click="playSong(row.i, { title: row.track, art: 'related' + row.i, len: row.len })"><ZIcon n="more" /></button>
      </span>
    </div>
    <p v-if="!list.length" class="z-empty">暂无匹配的示例歌曲</p>
  </div>
</template>
