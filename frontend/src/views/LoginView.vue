<script setup lang="ts">
import { ref } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { api, setToken } from '../api'
import { useStore } from '../stores'

const router = useRouter()
const route = useRoute()
const store = useStore()
const mode = ref<'login' | 'register'>('login')
const username = ref('')
const password = ref('')
const email = ref('')
const error = ref('')
const busy = ref(false)

async function submit() {
  if (!username.value || !password.value) { error.value = '请填写用户名和密码'; return }
  busy.value = true; error.value = ''
  try {
    const res: any = mode.value === 'login'
      ? await api.login({ username: username.value, password: password.value })
      : await api.register({ username: username.value, password: password.value, email: email.value || undefined })
    setToken(res.token)
    store.user = res.user
    store.fetchProfiles().catch(() => {})
    router.push((route.query.redirect as string) || '/home')
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
</script>

<template>
  <div class="login-page">
    <div class="login-left">
      <img src="/zhixian-logo.png" alt="知弦" class="logo" />
      <h1>闻弦知意，为你成歌。</h1>
      <p>从你的声音出发，融合 AI 与音乐创作，<br/>为你谱写独一无二的原创歌曲。</p>
      <div class="mountain-deco"></div>
    </div>
    <div class="login-right">
      <div class="login-card">
        <h2>{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</h2>
        <p class="zx-card-sub">{{ mode === 'login' ? '登录知弦，继续你的创作' : '加入知弦，开启音乐创作之旅' }}</p>
        <div class="zx-flex zx-gap-8" style="margin-bottom:20px">
          <span class="zx-tag clickable" :class="{active: mode==='login'}" @click="mode='login';error=''">登录</span>
          <span class="zx-tag clickable" :class="{active: mode==='register'}" @click="mode='register';error=''">注册</span>
        </div>
        <form @submit.prevent="submit">
          <label class="zx-field"><span>用户名</span><input v-model="username" class="zx-input" placeholder="请输入用户名" /></label>
          <label class="zx-field" v-if="mode==='register'"><span>邮箱（选填）</span><input v-model="email" class="zx-input" type="email" placeholder="用于找回账号" /></label>
          <label class="zx-field"><span>密码</span><input v-model="password" class="zx-input" type="password" placeholder="至少 6 位" /></label>
          <div v-if="error" class="zx-alert error">{{ error }}</div>
          <button class="zx-btn zx-btn-primary" style="width:100%;padding:12px" type="submit" :disabled="busy">
            <span v-if="busy" class="zx-spinner"></span>
            {{ busy ? '请稍候…' : (mode === 'login' ? '登录' : '创建账号') }}
          </button>
        </form>
        <p class="zx-hint" style="text-align:center;margin-top:20px">无需配置 AI Key，即可体验完整创作流程</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page { min-height: 100vh; display: grid; grid-template-columns: 1fr 1fr; }
.login-left { position: relative; overflow: hidden; padding: 60px; display: flex; flex-direction: column; justify-content: center; background: linear-gradient(135deg, #EAF4F6, #C8DFD8); }
.login-left .logo { width: 280px; margin-bottom: 40px; position: relative; z-index: 2; }
.login-left h1 { font-family: var(--zx-font-serif); font-size: 42px; color: var(--zx-indigo); margin: 0 0 16px; position: relative; z-index: 2; }
.login-left p { color: var(--zx-ink-2); font-size: 16px; line-height: 1.9; position: relative; z-index: 2; }
.mountain-deco { position: absolute; bottom: -60px; left: -40px; right: -40px; height: 320px; background: radial-gradient(ellipse at 30% 100%, rgba(21,124,136,.3), transparent 60%), radial-gradient(ellipse at 75% 100%, rgba(18,62,83,.35), transparent 55%); }
.login-right { display: grid; place-items: center; padding: 40px; background: #fff; }
.login-card { width: 100%; max-width: 380px; }
.login-card h2 { font-family: var(--zx-font-serif); font-size: 28px; color: var(--zx-indigo); margin: 0 0 6px; }
@media (max-width: 800px) { .login-page { grid-template-columns: 1fr; } .login-left { display: none; } }
</style>
