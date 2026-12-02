<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { useStore } from '../stores'
import ZxIcon from '../components/common/ZxIcon.vue'

const store = useStore()
const router = useRouter()

const nickname = computed(() => store.user?.nickname || store.user?.username || '知弦用户')
const initial = computed(() => nickname.value.slice(0, 1))
const role = computed(() => (store.user?.role === 'admin' ? '管理员' : '知弦 Pro'))

const stats = computed(() => [
  { label: '我的作品', value: String(store.projects.length || 0), icon: 'music' },
  { label: '我的收藏', value: '324', icon: 'heart' },
  { label: '创建歌单', value: '12', icon: 'list' },
  { label: '获得播放', value: '1.8万', icon: 'chart' },
])

const menu1 = [
  { label: '我的收藏', icon: 'heart', path: '/my-music' },
  { label: '播放历史', icon: 'clock', path: '/my-music' },
  { label: '下载内容', icon: 'download', path: '/my-music' },
  { label: '我的歌单', icon: 'list', path: '/my-music' },
  { label: '我的作品', icon: 'album', path: '/works' },
]

const menu2 = [
  { label: '账号设置', icon: 'user', extra: '' },
  { label: '会员中心', icon: 'crown', extra: '知弦 Pro · 有效期至 2026-12-31' },
  { label: '创作偏好', icon: 'sparkle', extra: '风格 / 音色 / 常用设置' },
  { label: '消息通知', icon: 'bell', extra: '' },
  { label: '关于知弦', icon: 'doc', extra: 'v1.0.0' },
]

const cloudUsed = 12.6
const cloudTotal = 100
const cloudPct = Math.round((cloudUsed / cloudTotal) * 100)

function logout() {
  store.logout()
  router.push('/login')
}
</script>

<template>
  <div class="ac">
    <!-- 资料卡 -->
    <section class="ac-hero">
      <div class="hero-bg" />
      <div class="hero-shade" />
      <div class="hero-inner">
        <div class="avatar">{{ initial }}</div>
        <h2>
          {{ nickname }}
          <span class="pro-tag"><ZxIcon name="crown" :size="10" /> {{ role }}</span>
        </h2>
        <div class="level">
          <span>创作等级 Lv.5</span>
          <div class="level-bar"><i :style="{ width: '62%' }" /></div>
          <span class="level-num">12,480 / 20,000</span>
        </div>
        <p class="sign">以声写意，以歌传心。<button class="sign-edit"><ZxIcon name="edit" :size="11" /></button></p>
      </div>
    </section>

    <!-- 统计 -->
    <section class="ac-stats">
      <div v-for="s in stats" :key="s.label" class="stat">
        <ZxIcon :name="s.icon" :size="14" />
        <b>{{ s.value }}</b>
        <span>{{ s.label }}</span>
      </div>
    </section>

    <!-- 菜单 1 -->
    <section class="ac-menu">
      <button v-for="m in menu1" :key="m.label" class="row" @click="router.push(m.path)">
        <ZxIcon :name="m.icon" :size="15" />
        <span>{{ m.label }}</span>
        <ZxIcon name="right" :size="13" class="arrow" />
      </button>
      <div class="row cloud">
        <ZxIcon name="cloud" :size="15" />
        <span>云端空间</span>
        <div class="cloud-bar"><i :style="{ width: cloudPct + '%' }" /></div>
        <em>已用 {{ cloudUsed }} GB / {{ cloudTotal }} GB</em>
      </div>
    </section>

    <!-- 菜单 2 -->
    <section class="ac-menu">
      <button v-for="m in menu2" :key="m.label" class="row">
        <ZxIcon :name="m.icon" :size="15" />
        <span>{{ m.label }}</span>
        <em v-if="m.extra" class="soft">{{ m.extra }}</em>
        <ZxIcon name="right" :size="13" class="arrow" />
      </button>
    </section>

    <button class="logout" @click="logout">
      <ZxIcon name="close" :size="14" /> 退出登录
    </button>
  </div>
</template>

<style scoped>
.ac { max-width: 560px; margin: 0 auto; padding-bottom: 10px; }

/* 资料卡 */
.ac-hero {
  position: relative; border-radius: 14px; overflow: hidden;
  padding: 26px 22px 20px; text-align: center;
  border: 1px solid rgba(201, 161, 91, .3);
  box-shadow: var(--zx-shadow);
}
.hero-bg {
  position: absolute; inset: 0;
  background: url('/assets/banner-landscape.png') center / cover no-repeat;
}
.hero-shade {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(240, 249, 246, .58), rgba(232, 244, 241, .88));
}
.hero-inner { position: relative; z-index: 2; }
.avatar {
  width: 68px; height: 68px; margin: 0 auto 10px; border-radius: 50%;
  display: grid; place-items: center; font-family: var(--zx-serif);
  font-size: 26px; color: #F5EDDA;
  background: linear-gradient(145deg, #2E7C82, #12454F);
  border: 2px solid rgba(201, 161, 91, .6);
  box-shadow: 0 6px 18px rgba(10, 48, 58, .28);
}
.ac-hero h2 {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  font-size: 18px; color: var(--zx-ink); font-family: var(--zx-serif); letter-spacing: 1px;
}
.pro-tag {
  display: inline-flex; align-items: center; gap: 3px;
  padding: 1.5px 8px; border-radius: 999px; font-size: 9.5px; font-weight: 600;
  background: linear-gradient(135deg, #E4CB92, #B58E3E); color: #2B2413;
  font-family: var(--zx-font); letter-spacing: 0;
}
.level {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  margin-top: 11px; font-size: 10.5px; color: var(--zx-ink-2);
}
.level-bar {
  width: 122px; height: 4px; border-radius: 2px; background: rgba(22, 50, 58, .12);
  position: relative; overflow: hidden;
}
.level-bar i {
  position: absolute; left: 0; top: 0; bottom: 0; border-radius: 2px;
  background: linear-gradient(90deg, #157C88, #C9A15B);
}
.level-num { color: var(--zx-ink-3); font-variant-numeric: tabular-nums; }
.sign {
  display: inline-flex; align-items: center; gap: 5px;
  margin-top: 12px; font-size: 12px; color: var(--zx-ink-2); font-family: var(--zx-serif);
}
.sign-edit { border: 0; background: none; cursor: pointer; color: var(--zx-ink-3); padding: 0; display: grid; place-items: center; }

/* 统计 */
.ac-stats {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px;
  margin-top: 12px; background: var(--zx-line);
  border: 1px solid var(--zx-line); border-radius: 12px; overflow: hidden;
}
.stat {
  background: #fff; padding: 13px 8px; text-align: center;
  display: flex; flex-direction: column; align-items: center; gap: 3px;
  color: var(--zx-jade);
}
.stat b { font-size: 17px; color: var(--zx-ink); font-weight: 600; }
.stat span { font-size: 10.5px; color: var(--zx-ink-3); }

/* 菜单 */
.ac-menu {
  margin-top: 12px; background: #fff; border: 1px solid var(--zx-line);
  border-radius: 12px; overflow: hidden; box-shadow: var(--zx-shadow-sm);
}
.row {
  width: 100%; display: flex; align-items: center; gap: 11px;
  padding: 12px 16px; border: 0; border-bottom: 1px solid var(--zx-line-2);
  background: none; cursor: pointer; font-size: 13px; color: var(--zx-ink);
  text-align: left; transition: .14s;
}
.row:last-child { border-bottom: 0; }
.row:hover { background: var(--zx-paper-2); }
.row :deep(svg:first-child) { color: var(--zx-jade); }
.row span { flex: none; }
.row .arrow { margin-left: auto; color: var(--zx-ink-4); }
.row em { font-style: normal; font-size: 10.5px; color: var(--zx-ink-3); margin-left: auto; }
.row em.soft { color: var(--zx-ink-3); margin-right: 4px; }
.row.cloud .arrow { display: none; }
.cloud-bar {
  flex: 1; height: 4px; border-radius: 2px; background: var(--zx-paper-3);
  position: relative; overflow: hidden; margin: 0 4px 0 6px;
}
.cloud-bar i { position: absolute; left: 0; top: 0; bottom: 0; background: linear-gradient(90deg, #157C88, #2AA9B2); border-radius: 2px; }

.logout {
  width: 100%; margin-top: 14px; height: 40px; border-radius: 10px;
  border: 1px solid var(--zx-line); background: #fff;
  color: var(--zx-cinnabar); font-size: 13px; cursor: pointer;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  transition: .16s;
}
.logout:hover { border-color: rgba(181, 53, 42, .4); background: rgba(181, 53, 42, .04); }
</style>
