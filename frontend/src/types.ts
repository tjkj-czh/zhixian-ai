export interface User {
  id: string
  username: string
  display_name: string
  email: string | null
  role: 'user' | 'admin'
  tenant_id: string
  is_active: boolean
}

export interface AuthResult {
  token: string
  token_type: string
  expires_in: number
  user: User
}

export interface VoiceProfile {
  id: string
  name: string
  source: string
  profile_version: string
  min_midi: number
  max_midi: number
  voice_type: string
  confidence: number
  features: Record<string, any>
  consent_scope: Record<string, any>
  created_at: string
}

export interface ProjectVersion {
  id: string
  version_no: number
  parent_ids: string[]
  change_note: string | null
  qc_status: string
  is_current: boolean
  created_at: string | null
}

export interface Project {
  id: string
  title: string
  topic: string
  status: string
  head_version_id: string | null
  revision: number
  audio_url: string
  created_at: string | null
  updated_at: string | null
  lyrics?: { title?: string; sections?: { type: string; lines: string[] }[] } | null
  score?: any
  spec?: any
  versions?: ProjectVersion[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface AgentSession {
  id: string
  title: string
  messages?: ChatMessage[]
  updated_at?: string | null
}

export interface Track {
  id: string
  title: string
  artist: string
  genre: string
  length: string
  cover: string
  sub?: string
}
