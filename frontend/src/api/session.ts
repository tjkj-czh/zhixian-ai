/**
 * 单一会话真源（保守架构整改）。
 *
 * 正式运行中，登录态由 V3.3 派生引擎通过 HttpOnly Refresh Cookie 恢复，
 * Access Token 由引擎写入 localStorage（历史兼容层，视觉与功能 1:1 不变）。
 * Vue 层不再各自散落 localStorage 读写：所有 token / 用户身份的读取统一走本模块，
 * 内存态优先，缺失时回退引擎存储，确保 Axios 与 AuthStore 使用同一份会话。
 *
 * 说明：Access Token 的内存化需同步改造引擎（属视觉高风险区），按用户
 * "样式零改动、保守消除空壳"的决策保留引擎存储作为兼容层；本模块收敛了
 * Vue 侧的重复实现，为后续彻底内存化留出单一改造点。
 */
import type { User } from '../types'

const TOKEN_KEY = 'zx-token'
const USER_KEY = 'zx-user'

let memoryToken: string | null = null
let memoryUser: User | null = null

export function getToken(): string | null {
  if (memoryToken) return memoryToken
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

export function setToken(token: string | null, user?: User | null): void {
  memoryToken = token
  if (user !== undefined) memoryUser = user
  // 与引擎兼容层同步：引擎依赖 localStorage 维持其登录态与视觉
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
    if (user !== undefined) {
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
      else localStorage.removeItem(USER_KEY)
    }
  } catch {
    /* 存储不可用时仅保留内存态 */
  }
}

export function getUser(): User | null {
  if (memoryUser) return memoryUser
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as User) : null
  } catch {
    return null
  }
}

/** 仅同步用户身份，不动 token（用于 /auth/me 会话恢复后的状态同步） */
export function setUser(user: User | null): void {
  memoryUser = user
  try {
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
    else localStorage.removeItem(USER_KEY)
  } catch {
    /* ignore */
  }
}

export function clearSession(): void {
  memoryToken = null
  memoryUser = null
  try {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  } catch {
    /* ignore */
  }
}
