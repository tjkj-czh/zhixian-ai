<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useStore } from '../../stores'
import UserSidebar from './UserSidebar.vue'
import UserTopbar from './UserTopbar.vue'
import Player from '../music/Player.vue'

const route = useRoute()
const router = useRouter()
const store = useStore()

const theme = computed(() => (route.meta.theme === 'light' ? 'theme-light' : 'theme-dark'))

onMounted(async () => {
  if (!store.user) await store.fetchMe()
  store.fetchProfiles().catch(() => {})
  store.fetchProjects().catch(() => {})
})

function onSearch(q: string) {
  router.push({ path: '/search', query: { q } })
}
</script>

<template>
  <div class="zx-shell" :class="theme">
    <div class="zx-body">
      <UserSidebar />
      <div class="zx-main">
        <UserTopbar @search="onSearch" />
        <main class="zx-content">
          <router-view />
        </main>
      </div>
    </div>
    <Player />
  </div>
</template>
