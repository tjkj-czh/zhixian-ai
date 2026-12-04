import { shallowRef } from 'vue'
import type { User } from '../types'

let token: string | null = null
let generation = 0
let sessionId: string | null = null
const cleanups = new Set<() => void>()
export const sessionUser = shallowRef<User | null>(null)

export function snapshot() {
  return {
    generation,
    sessionId,
    userId: sessionUser.value?.id,
    tenantId: sessionUser.value?.tenant_id,
  }
}
export type SessionSnapshot = ReturnType<typeof snapshot>

export function isCurrent(s: SessionSnapshot) {
  const current = snapshot()
  return s.generation === current.generation && s.sessionId === current.sessionId
    && s.userId === current.userId && s.tenantId === current.tenantId
}

export function onSessionReset(cleanup: () => void) {
  cleanups.add(cleanup)
  return () => cleanups.delete(cleanup)
}

function clearPrivateStorage() {
  try {
    for (const key of ['zx-token', 'zx-user', 'zx-active-profile', 'zx-project', 'zx-lyrics']) {
      localStorage.removeItem(key)
    }
    sessionStorage.removeItem('zx-creation-handoff')
  } catch { /* Storage can be disabled. */ }
}
clearPrivateStorage()

export function clearSession() {
  generation++
  token = null
  sessionId = null
  sessionUser.value = null
  clearPrivateStorage()
  for (const cleanup of cleanups) cleanup()
}

export function getToken() { return token }

export function acceptSession(value: string, user: User, id: string) {
  if (sessionId !== id || sessionUser.value?.id !== user.id || sessionUser.value?.tenant_id !== user.tenant_id) {
    clearSession()
  }
  token = value
  sessionId = id
  sessionUser.value = user
}

let cookieOperations: Promise<unknown> = Promise.resolve()
export function withSessionCookie<T>(operation: () => Promise<T>): Promise<T> {
  const next = cookieOperations.catch(() => undefined).then(async () =>
    typeof navigator !== 'undefined' && navigator.locks
      ? navigator.locks.request('zx-session-cookie', operation)
      : operation(),
  )
  cookieOperations = next
  return next
}
