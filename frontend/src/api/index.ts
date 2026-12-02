import axios, { type AxiosInstance } from 'axios'

const TOKEN_KEY = 'zhixian_token'
const API_BASE = '/api/v1'

const http: AxiosInstance = axios.create({ baseURL: API_BASE, timeout: 180000 })

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const msg = err.response?.data?.detail || err.response?.data?.error?.message || err.message || '请求失败'
    if (err.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY)
      if (!location.pathname.includes('login')) location.href = '/login'
    }
    return Promise.reject(new Error(typeof msg === 'string' ? msg : '请求失败'))
  },
)

export const setToken = (t: string) => localStorage.setItem(TOKEN_KEY, t)
export const clearToken = () => localStorage.removeItem(TOKEN_KEY)
export const getToken = () => localStorage.getItem(TOKEN_KEY)

// 响应拦截器已经返回 res.data，这里把类型同步修正为“已解包的数据”，
// 避免调用方仍按 AxiosResponse 访问 .data，或误以为返回体上没有业务字段。
const unwrap = <T = any>(p: Promise<any>): Promise<T> => p as Promise<T>

export const api = {
  register: (d: any) => unwrap(http.post('/auth/register', d)),
  login: (d: any) => unwrap(http.post('/auth/login', d)),
  me: () => unwrap(http.get('/auth/me')),

  uploadVoice: (fd: FormData) => unwrap(http.post('/voice/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })),
  rangeTest: (d: any) => unwrap(http.post('/voice/range-test', d)),
  listProfiles: () => unwrap(http.get('/voice/profiles')),
  getProfile: (id: string) => unwrap(http.get(`/voice/profiles/${id}`)),
  recommend: (id: string, topic: string) => unwrap(http.get(`/voice/profiles/${id}/recommend`, { params: { topic } })),

  compose: (d: any) => unwrap(http.post('/projects/compose', d)),
  listProjects: () => unwrap(http.get('/projects')),
  getProject: (id: string) => unwrap(http.get(`/projects/${id}`)),
  revise: (id: string, instruction: string) => unwrap(http.post(`/projects/${id}/revise`, { instruction })),
  deleteProject: (id: string) => unwrap(http.delete(`/projects/${id}`)),
  activateVersion: (pid: string, vid: string) => unwrap(http.post(`/projects/${pid}/versions/${vid}/activate`)),
  audioUrl: (id: string) => `${API_BASE}/projects/${id}/audio`,

  createSession: (d: any = {}) => unwrap(http.post('/assistant/sessions', d)),
  listSessions: () => unwrap(http.get('/assistant/sessions')),
  getSession: (id: string) => unwrap(http.get(`/assistant/sessions/${id}`)),
  chat: (id: string, message: string) => unwrap(http.post(`/assistant/sessions/${id}/chat`, { message })),

  adminOverview: () => unwrap(http.get('/admin/overview')),
  adminModels: () => unwrap(http.get('/admin/models')),
  adminProbeModel: (d: any) => unwrap(http.post('/admin/models/probe', d)),
  adminToggleModel: (id: string) => unwrap(http.post(`/admin/models/${id}/toggle`)),
  adminTasks: (params?: any) => unwrap(http.get('/admin/tasks', { params })),
  adminUsers: () => unwrap(http.get('/admin/users')),
  adminToggleUser: (id: string) => unwrap(http.post(`/admin/users/${id}/toggle`)),
  adminQuotas: () => unwrap(http.get('/admin/quotas')),
  adminAudit: () => unwrap(http.get('/admin/audit')),
  adminCosts: () => unwrap(http.get('/admin/costs')),
}

export default http
