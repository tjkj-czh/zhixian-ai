<script setup lang="ts">
import VoiceDialogs from './components/VoiceDialogs.vue'
import { RouterView, useRouter } from 'vue-router'
import { onMounted, onBeforeUnmount } from 'vue'
import { pageLevel, useAuthStore } from './stores/auth'
import { useGlobalBehaviors } from './composables/globalBehaviors'

/** 正式应用根组件：RouterView 渲染真实页面组件（布局层提供页面壳）。 */
useGlobalBehaviors()

const router = useRouter()
const auth = useAuthStore()
function guardPageLink(event: MouseEvent) {
  if (auth.isLoggedIn || event.defaultPrevented || event.button !== 0 || event.metaKey
      || event.ctrlKey || event.shiftKey || event.altKey) return
  const link = (event.target as Element).closest?.<HTMLAnchorElement>('a[href^="#"]:not([download])')
  if (!link || (link.target && link.target !== '_self')) return
  const name = link.hash.slice(1)
  if (pageLevel(name) !== 'user') return
  event.preventDefault()
  void router.push({ name })
}
onMounted(() => document.addEventListener('click', guardPageLink))
onBeforeUnmount(() => document.removeEventListener('click', guardPageLink))
</script>

<template>
  <RouterView />
  <VoiceDialogs />
</template>
