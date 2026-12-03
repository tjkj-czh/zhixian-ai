/**
 * 单一认证状态真源（P0-04 完成：Access Token 仅存运行时内存）。
 *
 * 安全约束（任务书 P0-04）：
 *  - Access Token 只保存在本模块的内存变量中，禁止写入 localStorage /
 *    sessionStorage / IndexedDB 等持久化存储；
 *  - 用户身份同样不入持久化存储，页面刷新后由 HttpOnly Refresh Cookie
 *    经 POST /auth/refresh 恢复会话（bootstrap()）；
 *  - 旧 zx-token / zx-user 缓存在本模块首次加载时主动清除（历史遗留清理）。
 *
 * Cookie 由后端签发（Secure / SameSite=Lax / Path=/api/v1/auth），前端不读写。
 */
import type { User } from '../types'

const LEGACY_TOKEN_KEY = 'zx-token'
const LEGACY_USER_KEY = 'zx-user'

let memoryToken: string | null = null
let memoryUser: User | null = null

/* 历史遗留清理：旧版本曾把 token/user 写入 localStorage（任务书明令禁止），
   模块加载即清除，后续任何代码路径都不再写入。 */
try {
  localStorage.removeItem(LEGACY_TOKEN_KEY)
  localStorage.removeItem(LEGACY_USER_KEY)
} catch { /* ignore */ }

export function getToken(): string | null {
  return memoryToken
}

export function setToken(token: string | null, user?: User | null): void {
  memoryToken = token
  if (user !== undefined) memoryUser = user
}

export function getUser(): User | null {
  return memoryUser
}

/** 仅同步用户身份，不动 token（用于 /auth/me / /auth/refresh 响应后的状态同步） */
export function setUser(user: User | null): void {
  memoryUser = user
}

export function clearSession(): void {
  memoryToken = null
  memoryUser = null
  try {
    localStorage.removeItem(LEGACY_TOKEN_KEY)
    localStorage.removeItem(LEGACY_USER_KEY)
  } catch { /* ignore */ }
}
