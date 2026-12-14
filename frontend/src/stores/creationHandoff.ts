import { shallowRef } from 'vue'
import { http } from '../api/http'
import { isCurrent, onSessionReset, snapshot } from '../api/session'
import type { CreationHandoff, CreativeBrief, VoiceProfile } from '../types'

const ttl = 30 * 60 * 1000
const pending = shallowRef<{ handoff: CreationHandoff; expiresAt: number } | null>(null)
export function clearHandoff() { pending.value = null }
onSessionReset(clearHandoff)
let assistantBrief: CreativeBrief | null = null
onSessionReset(() => { assistantBrief = null })

export function setAssistantBrief(brief: CreativeBrief) {
  assistantBrief = { ...brief }
}

export function takeAssistantBrief() {
  const brief = assistantBrief
  assistantBrief = null
  return brief
}

export function saveHandoff(handoff: CreationHandoff) {
  pending.value = { handoff, expiresAt: Date.now() + ttl }
}

export async function loadHandoff(signal: AbortSignal) {
  const entry = pending.value
  if (!entry) return null
  const session = snapshot()
  const { handoff } = entry
  try {
    if (entry.expiresAt <= Date.now()) throw new Error('声音参数已过期，请重新获取推荐')
    const { data } = await http.get<{ profile: VoiceProfile }>('/voice/profiles/' + encodeURIComponent(handoff.voice_profile_id), { signal })
    const profile = data.profile
    if (!isCurrent(session) || signal.aborted || pending.value !== entry) return null
    if (entry.expiresAt <= Date.now()) throw new Error('声音参数已过期，请重新获取推荐')
    if (profile.profile_version !== handoff.profile_version || profile.min_midi !== handoff.min_midi
        || profile.max_midi !== handoff.max_midi || profile.measurement_source !== handoff.measurement_source) {
      throw new Error('声音画像已更新，请重新获取推荐')
    }
    return handoff
  } catch (error) {
    if (signal.aborted || !isCurrent(session)) return null
    if (pending.value === entry) clearHandoff()
    throw error
  }
}

