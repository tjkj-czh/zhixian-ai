<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useStore } from '../../stores'
import ZxIcon from '../common/ZxIcon.vue'

const emit = defineEmits<{ (e: 'search', q: string): void }>()
const route = useRoute()
const router = useRouter()
const store = useStore()
const q = ref('')

const navs = [
  { label: '首页', path: '/home' },
  { label: 'AI 创作', path: '/create' },
  { label: '发现音乐', path: '/community' },
  { label: '音乐库', path: '/works' },
  { label: '我的音乐', path: '/my-music' },
  { label: '个人中心', path: '/account' },
]

const nickname = computed(() => store.user?.nickname || store.user?.username || '知弦用户')
const initial = computed(() => nickname.value.slice(0, 1))

function isActive(p: string) {
  if (p === '/home') return route.path === '/home'
  if (p === '/create') return ['/create', '/studio'].includes(route.path)
  return route.path === p
}

function submit() {
  const v = q.value.trim()
  if (!v) return
  emit('search', v)
  router.push({ path: '/search', query: { q: v } })
}
</script>

<template>
  <header class="zx-topbar">
    <nav class="tnav">
      <button
        v-for="n in navs" :key="n.path"
        class="tnav-item" :class="{ active: isActive(n.path) }"
        @click="router.push(n.path)"
      >{{ n.label }}</button>
    </nav>

    <div class="tspace" />

    <div class="tsearch">
      <ZxIcon name="search" :size="14" />
      <input
        v-model="q" type="text" placeholder="搜索歌曲、歌手、风格或灵感..."
        @keyup.enter="submit"
      />
    </div>

    <button class="ticon" title="消息通知">
      <ZxIcon name="bell" :size="17" />
      <i class="dot" />
    </button>

    <div class="tuser">
      <span class="tname">{{ nickname }}</span>
      <span class="tpro">Pro 会员</span>
    </div>
    <div class="tavatar">{{ initial }}</div>
  </header>
</template>

<style scoped>
.zx-topbar {
  height: var(--zx-topbar-h); flex: none;
  display: flex; align-items: center; gap: 10px;
  padding: 0 20px 0 24px; position: relative; z-index: 2;
}
.theme-dark .zx-topbar { border-bottom: 1px solid rgba(255, 255, 255, .05); }
.theme-light .zx-topbar { background: rgba(251, 253, 251, .92); border-bottom: 1px solid var(--zx-line); }

.tnav { display: flex; align-items: center; gap: 4px; }
.tnav-item {
  position: relative; height: var(--zx-topbar-h); padding: 0 12px;
  border: 0; background: none; cursor: pointer; font-size: 13.5px;
  color: var(--zx-deep-text-2); transition: .16s; white-space: nowrap;
}
.theme-light .tnav-item { color: var(--zx-ink-2); }
.tnav-item:hover { color: var(--zx-gold-3); }
.theme-light .tnav-item:hover { color: var(--zx-jade); }
.tnav-item.active { color: #fff; font-weight: 600; }
.theme-light .tnav-item.active { color: var(--zx-ink); }
.tnav-item.active::after {
  content: ''; position: absolute; left: 50%; bottom: 9px; transform: translateX(-50%);
  width: 18px; height: 2px; border-radius: 2px;
  background: linear-gradient(90deg, transparent, var(--zx-gold-2), transparent);
}
.theme-light .tnav-item.active::after {
  background: linear-gradient(90deg, transparent, var(--zx-jade), transparent);
}

.tspace { flex: 1; }

.tsearch {
  display: flex; align-items: center; gap: 7px;
  width: 232px; height: 32px; padding: 0 12px;
  border-radius: 999px; color: var(--zx-deep-text-3);
  background: rgba(255, 255, 255, .08);
  border: 1px solid rgba(255, 255, 255, .13);
  transition: .18s;
}
.theme-light .tsearch {
  background: #fff; border-color: var(--zx-line); color: var(--zx-ink-3);
}
.tsearch:focus-within { border-color: rgba(201, 161, 91, .55); background: rgba(255, 255, 255, .12); }
.theme-light .tsearch:focus-within { border-color: var(--zx-jade); }
.tsearch input {
  flex: 1; min-width: 0; border: 0; background: none; outline: none;
  font-size: 12px; color: var(--zx-deep-text);
}
.theme-light .tsearch input { color: var(--zx-ink); }
.tsearch input::placeholder { color: var(--zx-deep-text-3); }
.theme-light .tsearch input::placeholder { color: var(--zx-ink-4); }

.ticon {
  position: relative; width: 30px; height: 30px; border: 0; border-radius: 50%;
  display: grid; place-items: center; cursor: pointer; background: transparent;
  color: var(--zx-deep-text-2); transition: .16s;
}
.theme-light .ticon { color: var(--zx-ink-2); }
.ticon:hover { background: rgba(255, 255, 255, .1); color: var(--zx-gold-3); }
.theme-light .ticon:hover { background: var(--zx-paper-2); color: var(--zx-jade); }
.ticon .dot {
  position: absolute; top: 6px; right: 6px; width: 5px; height: 5px;
  border-radius: 50%; background: var(--zx-cinnabar);
  box-shadow: 0 0 0 1.5px rgba(10, 55, 66, .9);
}

.tuser { display: flex; align-items: center; gap: 6px; margin-left: 2px; flex: none; }
.tname { font-size: 12.5px; color: var(--zx-deep-text); max-width: 84px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.theme-light .tname { color: var(--zx-ink); }
.tpro {
  flex: none; display: inline-flex; align-items: center;
  font-size: 9.5px; line-height: 1.25; padding: 2px 7px; border-radius: 3px;
  background: linear-gradient(135deg, #D8BC7E, #A9822F); color: #2B2313; font-weight: 600;
  white-space: nowrap;
}

.tavatar {
  width: 30px; height: 30px; border-radius: 50%; flex: none;
  display: grid; place-items: center; cursor: pointer;
  font-size: 12px; color: #F2E8D2; font-family: var(--zx-serif);
  background: linear-gradient(140deg, #2E7C82, #14454F);
  border: 1.5px solid rgba(201, 161, 91, .55);
  box-shadow: 0 2px 8px rgba(0, 0, 0, .2);
}

@media (max-width: 1280px) {
  .tsearch { width: 178px; }
  .tname, .tpro { display: none; }
}
</style>
