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
  session_id: string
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
  confidence?: number | null
  measurement_source?: string | null
  algorithm_version?: string | null
  comfort_min_midi?: number | null
  comfort_max_midi?: number | null
  data_quality?: Record<string, unknown>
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
  instruments?: string[]
  created_at: string | null
}

export interface Project {
  id: string
  title: string
  topic: string
  status: string
  head_version_id: string | null
  revision: number
  version_no?: number | null
  instruments?: string[]
  has_midi?: boolean
  has_cover?: boolean
  cover_state?: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | null
  cover_error?: string | null
  midi_url?: string | null
  synth?: { audio_kind?: string } | null
  audio_url: string
  created_at: string | null
  updated_at: string | null
  lyrics?: { title?: string; sections?: { type: string; lines: (string | { text: string })[] }[] } | null
  score?: any
  spec?: any
  versions?: ProjectVersion[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  engine?: 'llm' | 'template'
}

export interface CreativeBrief {
  topic: string
  mood: string
  style: string
  clues: string
}

export interface AgentSessionSummary {
  id: string
  title: string
  updated_at: string | null
}

export interface AgentSession extends AgentSessionSummary {
  messages: ChatMessage[]
  engine: 'llm' | 'template' | null
  brief: CreativeBrief | null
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

export interface CreationHandoff {
  voice_profile_id: string
  profile_version: string
  measurement_source: string | null
  topic: string
  recommended_style: string
  bpm: number
  key: string
  mode: 'major' | 'minor'
  min_midi: number
  max_midi: number
  comfortable_range: { min_midi: number | null; max_midi: number | null; min_note: string | null; max_note: string | null }
  rule_score: number
  basis: string[]
}
