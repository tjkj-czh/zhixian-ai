import axios, { AxiosError } from 'axios'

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

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('zx-token')
  if (token) config.headers.Authorization = 'Bearer ' + token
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
      localStorage.removeItem('zx-token')
      localStorage.removeItem('zx-user')
    }
    return Promise.reject(new ApiError(message, status, code))
  },
)
