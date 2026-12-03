import axios, { AxiosError } from 'axios'
import { clearSession, getToken, setToken, getUser, setUser } from './session'

export class ApiError extends Error {
  status: number
  code: string

  constructor(message: string, status = 0, code = 'unknown') {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
  }
}

export const http = axios.create({
  baseURL: '/api/v1',
  timeout: 15000,
  withCredentials: true,
})

/** 请求发出时的 token 快照，避免迟到的 401 清理掉已经更新的会话。 */
type SnapshotConfig = { __tokenAtRequest?: string; __retried?: boolean }

http.interceptors.request.use((config) => {
  // 单一会话真源：Access Token 由 session 模块统一提供（仅内存，P0-04）
  const token = getToken()
  if (token) config.headers.Authorization = 'Bearer ' + token
  ;(config as SnapshotConfig).__tokenAtRequest = token || ''
  return config
})

/* ===== 401 单飞刷新（P0-05）=====
   - 并发 401 共享同一次 /auth/refresh 请求（刷新风暴防护）；
   - 每个原始请求至多自动重试一次（__retried 标记），避免副作用请求重复执行；
   - 刷新失败 → 清理会话 + 通知 AuthStore 展示失效提示（不虚假提示成功）。 */
let refreshInFlight: Promise<string | null> | null = null

const unauthorizedListeners: Array<() => void> = []
export function onUnauthorized(listener: () => void) {
  unauthorizedListeners.push(listener)
  return () => {
    const i = unauthorizedListeners.indexOf(listener)
    if (i > -1) unauthorizedListeners.splice(i, 1)
  }
}
function notifyUnauthorized() {
  unauthorizedListeners.forEach((fn) => { try { fn() } catch { /* ignore */ } })
}

async function doRefresh(): Promise<string | null> {
  // HttpOnly Refresh Cookie 由浏览器自动携带（withCredentials）
  const { data } = await axios.post('/api/v1/auth/refresh', null, { withCredentials: true })
  const token: string | null = data?.token ?? data?.access_token ?? null
  if (!token) throw new ApiError('刷新接口未返回令牌', 500)
  setToken(token, data?.user !== undefined ? data.user : getUser())
  if (data?.user) setUser(data.user)
  return token
}

function singleFlightRefresh(): Promise<string | null> {
  if (!refreshInFlight) {
    refreshInFlight = doRefresh().catch((e) => {
      // 刷新失败：会话彻底失效（撤销 / 过期 / 停用 / 网络异常）
      clearSession()
      notifyUnauthorized()
      throw e
    }).finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

http.interceptors.response.use(
  (res) => res,
  async (err: AxiosError<{ detail?: string | { message?: string; code?: string } }>) => {
    const status = err.response?.status ?? 0
    const detail = err.response?.data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : detail?.message || (status === 401 ? '登录已失效，请重新登录' : err.message)
    const code = typeof detail === 'object' && detail?.code ? detail.code : 'http_' + status
    const config = err.config as SnapshotConfig | undefined

    if (status === 401 && config && !config.__retried && !String((config as { url?: string }).url || '').includes('/auth/refresh')) {
      config.__retried = true
      const sent = config.__tokenAtRequest ?? ''
      const current = getToken() || ''
      // 只对「发出该请求时所用的会话」做刷新重试；若期间已重新登录（token 变化），
      // 这条迟到 401 属于旧会话，不得触发刷新也不得抹掉新会话。
      if (sent === current) {
        try {
          const fresh = await singleFlightRefresh()
          if (fresh && fresh !== sent) {
            ;(config as { headers: Record<string, string> }).headers.Authorization = 'Bearer ' + fresh
            return http.request(config as never)
          }
        } catch {
          return Promise.reject(new ApiError(message, 401, code))
        }
      }
      return Promise.reject(new ApiError(message, 401, code))
    }

    if (status === 401) {
      // 刷新接口自身 401 或已重试仍 401：只清理发出该请求时所用的会话
      const sent = config?.__tokenAtRequest ?? ''
      const current = getToken() || ''
      if (sent === current) clearSession()
    }
    return Promise.reject(new ApiError(message, status, code))
  },
)
