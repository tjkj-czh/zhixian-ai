<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ZxIcon from '../common/ZxIcon.vue'

const route = useRoute()
const router = useRouter()
const createOpen = ref(true)

interface Item {
  label: string; icon: string; path: string; tab?: string
  children?: Item[]
}

const mainItems: Item[] = [
  { label: '音乐发现', icon: 'home', path: '/home' },
  { label: '发现音乐', icon: 'compass', path: '/community' },
  { label: '我的音乐', icon: 'music', path: '/my-music' },
]

const createChildren: Item[] = [
  { label: '声音测评', icon: 'mic', path: '/voice-lab' },
  { label: 'AI 作词', icon: 'pen', path: '/create' },
  { label: 'AI 作曲', icon: 'piano', path: '/studio' },
  { label: '智能编曲', icon: 'wave', path: '/studio' },
  { label: 'AI 演唱', icon: 'guitar', path: '/create' },
  { label: '音乐工作站', icon: 'headphone', path: '/studio' },
]

const myItems: Item[] = [
  { label: '我的作品', icon: 'album', path: '/works' },
  { label: '我的收藏', icon: 'heart', path: '/my-music', tab: 'fav' },
  { label: '最近播放', icon: 'clock', path: '/my-music', tab: 'recent' },
  { label: '我的下载', icon: 'download', path: '/my-music', tab: 'download' },
  { label: '个人中心', icon: 'user', path: '/account' },
]

function isActive(it: Item) {
  if (it.tab) return route.path === it.path && route.query.tab === it.tab
  if (it.path === '/my-music') return route.path === it.path && !route.query.tab
  return route.path === it.path
}

const createActive = computed(() => createChildren.some((c) => route.path === c.path))

function go(it: Item) {
  router.push({ path: it.path, query: it.tab ? { tab: it.tab } : undefined })
}
</script>

<template>
  <aside class="zx-sidebar">
    <!-- logo -->
    <div class="brand">
      <div class="brand-seal">
        <svg viewBox="0 0 44 44" width="42" height="42">
          <circle cx="22" cy="22" r="20.4" fill="none" stroke="url(#g)" stroke-width="1.4" />
          <circle cx="22" cy="22" r="17" fill="none" stroke="rgba(201,161,91,.34)" stroke-width=".6" />
          <path d="M13 27.4c3.6-2.2 5.4-6 6.6-10.8M22 28c2.4-3 4-6.6 4.6-11.4" stroke="url(#g)" stroke-width="1.3" fill="none" stroke-linecap="round" />
          <defs>
            <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stop-color="#EADFC2" />
              <stop offset="55%" stop-color="#C9A15B" />
              <stop offset="100%" stop-color="#9C7838" />
            </linearGradient>
          </defs>
        </svg>
        <span class="brand-word">知弦</span>
      </div>
      <div class="brand-text">
        <b>知弦</b>
        <i>ZHIXIAN</i>
      </div>
      <span class="brand-stamp">乐</span>
    </div>

    <nav class="nav">
      <button
        v-for="it in mainItems" :key="it.path + it.label"
        class="nav-item" :class="{ active: isActive(it) }"
        @click="go(it)"
      >
        <ZxIcon :name="it.icon" :size="15" />
        <span>{{ it.label }}</span>
        <ZxIcon v-if="isActive(it)" name="right" :size="12" class="arrow" />
      </button>

      <!-- AI 创作工坊 分组 -->
      <button class="nav-item" :class="{ active: createActive }" @click="createOpen = !createOpen">
        <ZxIcon name="sparkle" :size="15" />
        <span>AI 创作工坊</span>
        <ZxIcon :name="createOpen ? 'up' : 'down'" :size="12" class="arrow" />
      </button>
      <div v-show="createOpen" class="subnav">
        <button
          v-for="c in createChildren" :key="c.label"
          class="sub-item" :class="{ active: route.path === c.path && c.label === 'AI 作词' }"
          @click="go(c)"
        >
          {{ c.label }}
        </button>
      </div>

      <div class="nav-sep" />

      <button
        v-for="it in myItems" :key="it.label"
        class="nav-item" :class="{ active: isActive(it) }"
        @click="go(it)"
      >
        <ZxIcon :name="it.icon" :size="15" />
        <span>{{ it.label }}</span>
      </button>
    </nav>

    <!-- 底部山水装饰（纯 CSS/SVG，避免图片带文字） -->
    <div class="scenery" aria-hidden="true">
      <svg viewBox="0 0 200 120" preserveAspectRatio="none" class="ridge">
        <path d="M0 96 L26 70 L44 82 L66 56 L88 78 L110 64 L134 86 L158 68 L180 84 L200 72 L200 120 L0 120 Z"
              fill="rgba(120,190,190,.16)" />
        <path d="M0 104 L30 86 L52 96 L78 78 L104 94 L130 84 L156 98 L182 86 L200 96 L200 120 L0 120 Z"
              fill="rgba(90,165,168,.14)" />
      </svg>
      <svg viewBox="0 0 64 48" class="pavilion">
        <path d="M4 20 Q32 2 60 20 Q32 14 4 20Z" fill="rgba(201,161,91,.30)" />
        <path d="M12 20 h40 v3 H12z" fill="rgba(201,161,91,.26)" />
        <path d="M14 23 v18 M50 23 v18 M20 23 v18 M44 23 v18" stroke="rgba(201,161,91,.26)" stroke-width="1.4" />
        <path d="M8 42 h48" stroke="rgba(201,161,91,.22)" stroke-width="1.6" />
      </svg>
      <div class="water" />
    </div>
  </aside>
</template>

<style scoped>
.zx-sidebar {
  width: var(--zx-sidebar-w); flex: none;
  background: linear-gradient(178deg, #0C3F4A 0%, #0A3742 42%, #062A33 100%);
  border-right: 1px solid rgba(201, 161, 91, .14);
  display: flex; flex-direction: column;
  position: relative; overflow: hidden; z-index: 3;
}

/* logo */
.brand {
  display: flex; align-items: center; gap: 8px;
  padding: 12px 14px 14px; position: relative; z-index: 2;
}
.brand-seal { position: relative; flex: none; }
.brand-word {
  position: absolute; inset: 0; display: grid; place-items: center;
  font-family: var(--zx-serif); font-size: 13px; color: #F0E4C6;
  letter-spacing: .5px; line-height: 1;
}
.brand-text { display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.brand-text b {
  font-family: var(--zx-serif); font-size: 19px; color: #F4EBD6;
  letter-spacing: 2px; line-height: 1.1;
}
.brand-text i {
  font-style: normal; font-size: 7px; letter-spacing: 2.4px;
  color: rgba(201, 161, 91, .82); transform: scale(.95); transform-origin: left;
}
.brand-stamp {
  position: absolute; right: 12px; top: 34px;
  width: 14px; height: 14px; display: grid; place-items: center;
  background: var(--zx-cinnabar); color: #FBEFE6; font-size: 9px;
  border-radius: 2px; font-family: var(--zx-serif);
}

/* 导航 */
.nav { flex: 1; overflow-y: auto; padding: 2px 10px 8px; position: relative; z-index: 2; }
.nav::-webkit-scrollbar { width: 0; }
.nav-item {
  width: 100%; height: 36px; display: flex; align-items: center; gap: 9px;
  padding: 0 10px; margin-bottom: 2px; border: 0; border-radius: 7px;
  background: transparent; color: #B9CFCE; font-size: 13px; cursor: pointer;
  transition: .16s; text-align: left;
}
.nav-item span { flex: 1; }
.nav-item:hover { background: rgba(255, 255, 255, .07); color: #E9F2F0; }
.nav-item.active {
  background: linear-gradient(100deg, rgba(238, 246, 242, .96), rgba(226, 238, 234, .86));
  color: #0C3C46; font-weight: 600;
  box-shadow: 0 3px 12px rgba(0, 0, 0, .18);
}
.nav-item.active :deep(svg) { color: #12626E; }
.nav-item .arrow { opacity: .55; }

.subnav { padding: 1px 0 5px 6px; }
.sub-item {
  width: 100%; height: 30px; display: flex; align-items: center;
  padding: 0 10px 0 24px; border: 0; border-radius: 6px; background: transparent;
  color: #94B0B2; font-size: 12.5px; cursor: pointer; transition: .15s; text-align: left;
  position: relative;
}
.sub-item::before {
  content: ''; position: absolute; left: 13px; width: 3px; height: 3px;
  border-radius: 50%; background: rgba(201, 161, 91, .5);
}
.sub-item:hover { color: #E4EEEA; background: rgba(255, 255, 255, .05); }
.sub-item.active { color: #EBD8A9; background: rgba(201, 161, 91, .12); }

.nav-sep {
  height: 1px; margin: 8px 4px 8px;
  background: linear-gradient(90deg, transparent, rgba(201, 161, 91, .26), transparent);
}

/* 底部山水剪影 */
.scenery {
  position: absolute; left: 0; right: 0; bottom: 0; height: 118px;
  pointer-events: none; z-index: 1; overflow: hidden;
  background: linear-gradient(180deg, transparent, rgba(5, 32, 39, .42));
}
.ridge { position: absolute; left: 0; right: 0; bottom: 0; width: 100%; height: 86px; }
.pavilion { position: absolute; right: 12px; bottom: 26px; width: 56px; height: 42px; opacity: .8; }
.water {
  position: absolute; left: -10%; right: -10%; bottom: 0; height: 42px;
  background:
    repeating-linear-gradient(180deg, rgba(140, 205, 205, .07) 0 1px, transparent 1px 7px),
    linear-gradient(180deg, transparent, rgba(120, 190, 192, .10));
  border-radius: 50% 50% 0 0 / 14px 14px 0 0;
}
</style>
