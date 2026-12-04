import axios, { type AxiosError, type InternalAxiosRequestConfig } from 'axios'
import {
  acceptSession, clearSession, getToken, isCurrent, onSessionReset, snapshot, withSessionCookie,
  type SessionSnapshot,
} from './session'
import type { AuthResult } from '../types'

export class ApiError extends Error {
  constructor(message: string, public status = 0, public code = 'unknown') {
    super(message)
    this.name = 'ApiError'
  }
}

export function sessionChanged() {
  return new ApiError('当前会话已更换', 0, 'session_changed')
}

const options = { baseURL: '/api/v1', timeout: 15000, withCredentials: true }
export const authHttp = axios.create(options)
export const http = axios.create(options)
type RequestSnapshot = InternalAxiosRequestConfig & {
  session?: SessionSnapshot
  sentToken?: string | null
  retried?: boolean
}

export function acceptAuth(data: AuthResult) {
  if (!data.token || !data.user || !data.session_id) throw new ApiError('认证响应缺少会话信息', 500)
  acceptSession(data.token, data.user, data.session_id)
}

type SessionNotice =
  | { type: 'login'; data: AuthResult }
  | { type: 'logout'; sessionId: string }
type RefreshResult = { data: AuthResult; completedAt: number }
type RefreshNotice =
  | { type: 'refresh-query'; sessionId: string }
  | { type: 'refreshed' | 'refresh-reply'; result: RefreshResult }

const channel = typeof BroadcastChannel === 'function' && typeof window !== 'undefined'
  ? new BroadcastChannel('zx-auth-v2') : null

export function announceSession(message: SessionNotice) { channel?.postMessage(message) }
export function onSessionNotice(listener: (message: SessionNotice) => void) {
  channel?.addEventListener('message', ({ data }: MessageEvent<SessionNotice | RefreshNotice>) => {
    if (data.type === 'login' || data.type === 'logout') listener(data)
  })
}

let lastRefresh: RefreshResult | undefined
let finishPeerWait: (() => void) | undefined
onSessionReset(() => { lastRefresh = undefined; finishPeerWait?.() })

function matchesSession(data: AuthResult, s: SessionSnapshot) {
  return data.session_id === s.sessionId && data.user?.id === s.userId && data.user?.tenant_id === s.tenantId
}

function fresh(result: RefreshResult) {
  return Date.now() < result.completedAt + (result.data.expires_in - 2) * 1000
}

channel?.addEventListener('message', ({ data: message }: MessageEvent<SessionNotice | RefreshNotice>) => {
  if (message.type !== 'refresh-query' && message.type !== 'refreshed' && message.type !== 'refresh-reply') return
  const session = snapshot()
  if (message.type === 'refresh-query') {
    if (message.sessionId === session.sessionId && lastRefresh && lastRefresh.data.token === getToken() && fresh(lastRefresh)) {
      channel.postMessage({ type: 'refresh-reply', result: lastRefresh } satisfies RefreshNotice)
    }
    return
  }
  const { result } = message
  if (!result || !fresh(result) || !matchesSession(result.data, session)
      || (lastRefresh && lastRefresh.completedAt >= result.completedAt)) return
  acceptAuth(result.data)
  lastRefresh = result
  finishPeerWait?.()
})

function waitForPeerRefresh(sessionId: string) {
  if (!channel) return Promise.resolve()
  // A tab can acquire the cookie lock before the browser delivers the previous tab's message.
  return new Promise<void>((resolve) => {
    const timer = window.setTimeout(finish, 350)
    function finish() {
      window.clearTimeout(timer)
      finishPeerWait = undefined
      resolve()
    }
    finishPeerWait = finish
    channel.postMessage({ type: 'refresh-query', sessionId } satisfies RefreshNotice)
  })
}

let flight: { generation: number; promise: Promise<void> } | undefined
const unauthorizedListeners = new Set<() => void>()
export function onUnauthorized(listener: () => void) { unauthorizedListeners.add(listener) }

function invalidate() {
  clearSession()
  unauthorizedListeners.forEach((listener) => listener())
}

export async function refreshCookie(expectedSession?: string) {
  const { data } = await authHttp.post<AuthResult>('/auth/refresh', null, {
    headers: expectedSession ? { 'X-ZX-Session': expectedSession } : undefined,
  })
  return data
}

function refresh(s: SessionSnapshot, sentToken: string | null) {
  if (flight?.generation === s.generation) return flight.promise
  const promise = withSessionCookie(async () => {
    if (!isCurrent(s)) throw sessionChanged()
    if (sentToken !== getToken()) return
    if (s.sessionId) await waitForPeerRefresh(s.sessionId)
    if (!isCurrent(s)) throw sessionChanged()
    if (sentToken !== getToken()) return
    try {
      const data = await refreshCookie(s.sessionId ?? undefined)
      if (!isCurrent(s)) throw sessionChanged()
      if (!matchesSession(data, s)) {
        throw new ApiError('刷新凭证与当前会话不匹配', 401, 'session_mismatch')
      }
      acceptAuth(data)
      lastRefresh = { data, completedAt: Date.now() }
      channel?.postMessage({ type: 'refreshed', result: lastRefresh } satisfies RefreshNotice)
    } catch (error) {
      const status = axios.isAxiosError(error) ? error.response?.status : (error as ApiError).status
      if (isCurrent(s) && (status === 401 || status === 403 || status === 409)) invalidate()
      throw error
    }
  }).finally(() => {
    if (flight?.promise === promise) flight = undefined
  })
  flight = { generation: s.generation, promise }
  return promise
}

// Synchronous interception binds the identity at the caller's invocation.
http.interceptors.request.use((config: RequestSnapshot) => {
  if (config.session && !isCurrent(config.session)) throw sessionChanged()
  config.session ??= snapshot()
  config.sentToken = getToken()
  if (config.sentToken) config.headers.set('Authorization', 'Bearer ' + config.sentToken)
  return config
}, (error) => { throw error }, { synchronous: true })

function apiError(error: AxiosError<{ detail?: unknown; error?: { message?: string; code?: string } }>) {
  const status = error.response?.status ?? 0
  const payload = error.response?.data
  const detail = payload?.detail ?? payload?.error
  const fields = detail as { message?: string; code?: string } | undefined
  return new ApiError(typeof detail === 'string' ? detail : fields?.message || error.message,
    status, fields?.code || 'http_' + status)
}

authHttp.interceptors.response.use(undefined, (error) => Promise.reject(apiError(error)))
const invalidCodes = new Set(['session_not_found', 'session_revoked', 'session_expired', 'session_mismatch',
  'user_not_found', 'tenant_mismatch', 'token_invalid', 'token_type_mismatch', 'account_disabled'])
const safeMethods = new Set(['get', 'head', 'options'])
http.interceptors.response.use((response) => {
  const config = response.config as RequestSnapshot
  if (config.session && !isCurrent(config.session)) throw sessionChanged()
  return response
}, async (error) => {
  const config = error.config as RequestSnapshot | undefined
  const s = config?.session
  if (s && !isCurrent(s)) throw sessionChanged()
  const failure = apiError(error)
  if (!config || !s?.sessionId || !config.sentToken) throw failure
  if (invalidCodes.has(failure.code) && (failure.status === 401 || failure.status === 403)) {
    if (getToken() === config.sentToken) invalidate()
    throw failure
  }
  if (failure.status !== 401 || failure.code !== 'token_expired' || config.retried) throw failure
  config.retried = true
  if (getToken() === config.sentToken) await refresh(s, config.sentToken)
  if (!isCurrent(s)) throw sessionChanged()
  // Leave writes to an explicit user retry, including multipart uploads.
  if (!safeMethods.has(config.method ?? 'get')) {
    throw new ApiError('会话已续期，请重新提交操作', 401, 'write_retry_required')
  }
  return http.request(config)
})
