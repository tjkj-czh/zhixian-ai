import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { api, getToken, clearToken } from '../api'

export interface VoiceProfile {
  id: string; name: string; source: string; profile_version: string
  min_midi: number; max_midi: number; voice_type: string
  confidence: number; features: any; created_at: string
}

export interface Project {
  id: string; title: string; topic: string; status: string
  head_version_id: string; revision: number; audio_url: string
  engine?: string
  lyrics?: any; score?: any; spec?: any; versions?: any[]
  created_at?: string; updated_at?: string
}

export interface PlayerTrack { id: string; title: string; cover?: string; url: string; subtitle?: string }

export const useStore = defineStore('main', () => {
  const user = ref<any>(null)
  const profiles = ref<VoiceProfile[]>([])
  const activeProfile = ref<VoiceProfile | null>(null)
  const projects = ref<Project[]>([])
  const currentProject = ref<Project | null>(null)

  const player = ref<PlayerTrack | null>(null)
  const playing = ref(false)
  const hasPlayer = computed(() => !!player.value)

  const isLogin = () => !!getToken()

  async function fetchMe() {
    if (!isLogin()) return null
    try {
      const res: any = await api.me()
      user.value = res.user
      return res.user
    } catch { clearToken(); return null }
  }

  async function fetchProfiles() {
    const res: any = await api.listProfiles()
    profiles.value = res.profiles || []
    if (!activeProfile.value && profiles.value.length) activeProfile.value = profiles.value[0]
    return profiles.value
  }

  async function fetchProjects() {
    const res: any = await api.listProjects()
    projects.value = res.projects || []
    return projects.value
  }

  function playTrack(t: PlayerTrack) {
    player.value = t
    playing.value = true
  }

  function logout() {
    clearToken()
    user.value = null
    profiles.value = []
    activeProfile.value = null
    projects.value = []
    currentProject.value = null
    player.value = null
  }

  return {
    user, profiles, activeProfile, projects, currentProject,
    player, playing, hasPlayer,
    isLogin, fetchMe, fetchProfiles, fetchProjects, playTrack, logout,
  }
})
