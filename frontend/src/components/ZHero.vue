<script setup lang="ts">
import ZIcon from './ZIcon.vue'
import { openIntro } from '../lib/actions'
import { useRouter } from 'vue-router'

/**
 * 英雄区（引擎 v2hero 的 Vue 原位移植）：light=false 深青金标，light=true 浅色无标。
 */
withDefaults(defineProps<{ light?: boolean }>(), { light: false })

const router = useRouter()
</script>

<template>
  <section class="z-hero" :class="{ 'z-hero-light': light }">
    <div class="z-hero-paint"></div>
    <div class="z-hero-copy">
      <img v-if="!light" class="z-hero-logo" src="/assets/logo-gold.png?v=20261210" alt="知弦">
      <h1>闻弦知意，为你成歌。</h1>
      <p>从你的声音出发，融合 AI 与音乐创作，<br>为你谱写独一无二的原创歌曲。</p>
      <div class="z-hero-actions">
        <button class="z-gold" @click="router.push({ name: 'create' })"><ZIcon n="music" />开始创作　→</button>
        <button class="z-outline" @click="openIntro()"><ZIcon n="play" />观看介绍</button>
      </div>
    </div>
  </section>
</template>
