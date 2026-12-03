<script setup lang="ts">
import ZIcon from '../components/ZIcon.vue'
import { useAuthStore } from '../stores/auth'
import { demoToast } from '../lib/actions'

/** 个人中心（引擎 v2profile 的 Vue 原位移植）。 */
const auth = useAuthStore()
const STATS: Array<[string, string, string]> = [
  ['music', '86', '我的作品'], ['heart', '324', '我的收藏'], ['list', '12', '创建歌单'], ['user', '1.8万', '获得播放'],
]
const PANEL_ITEMS = [
  [['favorites', '我的收藏', 'heart'], ['history', '播放历史', 'clock'], ['library', '下载内容', 'download'], ['playlist', '我的歌单', 'list'], ['projects', '我的作品', 'folder']],
  [['profile', '账号设置', 'settings'], ['member', '会员中心', 'lock'], ['report', '我的声音档案', 'wave'], ['create', '创作偏好', 'sliders'], ['profile', '关于知弦', 'music']],
]
const displayName = () => auth.user ? (auth.user.display_name || auth.user.username) : '未登录'
const roleLabel = () => auth.user ? (auth.user.role === 'admin' ? '管理员' : '知弦用户') : '访客'
const userLine = () => auth.user ? (auth.user.email || ('账号 ' + auth.user.username)) : '登录后可管理作品、声音档案与创作记录'
</script>

<template>
  <div class="z-profile-content">
    <section class="z-profile-hero">
      <div class="z-profile-avatar"><img class="" src="/assets/profile-avatar.webp" alt=""></div>
      <h1>{{ displayName() }} <em>{{ roleLabel() }}</em></h1>
      <p>{{ userLine() }}</p>
      <div class="z-profile-level">创作等级 Lv.5 <progress value="12480" max="20000"></progress><small>12,480 / 20,000</small></div>
    </section>
    <div class="z-profile-stats">
      <div v-for="[i, v, t] in STATS" :key="t">
        <ZIcon :n="i" /><b>{{ v }}</b><small>{{ t }}</small>
      </div>
    </div>
    <div class="z-profile-panels">
      <section v-for="(items, gi) in PANEL_ITEMS" :key="gi">
        <a v-for="[p, t, i] in items" :key="p + t" :href="'#' + p">
          <ZIcon :n="i" /><span>{{ t }}</span>
        </a>
      </section>
    </div>
    <button v-if="auth.isLoggedIn" class="z-outline" @click="auth.logout()"><ZIcon n="user" />退出登录</button>
    <button v-else class="z-outline" @click="auth.openAuthDialog('login')"><ZIcon n="user" />登录 / 注册</button>
    <p class="z-demo-note">{{ auth.isLoggedIn ? '账号数据由服务端会话提供' : '未登录状态下仅可浏览公共内容' }}</p>
  </div>
</template>
