import axios, { AxiosError } from 'axios'
import { clearSession, getToken } from './session'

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
type SnapshotConfig = { __tokenAtRequest?: string }

http.interceptors.request.use((config) => {
  // 单一会话真源：Access Token 由 session 模块统一提供（内存优先，兼容引擎层）
  const token = getToken()
  if (token) config.headers.Authorization = 'Bearer ' + token
  ;(config as SnapshotConfig).__tokenAtRequest = token || ''
  return config
})

http.interceptors.response.use(
  (res) => res,
  (err: AxiosError<{ detail?: string | { message?: string; code?: string } }>) => {
    const status = err.response?.status ?? 0
    const detail = err.response?.data?.detail
    const message =
      typeof detail === 'string'
        ? detail
        : detail?.message || (status === 401 ? '登录已失效，请重新登录' : err.message)
    const code = typeof detail === 'object' && detail?.code ? detail.code : 'http_' + status

    if (status === 401) {
      // 只清理发出该请求时所用的会话。若期间已重新登录（token 变化），
      // 这条迟到的 401 属于旧会话，不得抹掉刚写入的新会话。
      const sent = (err.config as SnapshotConfig | undefined)?.__tokenAtRequest ?? ''
      const current = getToken() || ''
      if (sent === current) {
        // 统一走单一会话真源清理，避免各模块重复 localStorage 操作
        clearSession()
      }
    }
    return Promise.reject(new ApiError(message, status, code))
  },
)
